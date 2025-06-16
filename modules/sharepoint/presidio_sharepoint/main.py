import requests
import os
import mimetypes
import urllib
import json
from datetime import datetime
from urllib.parse import urlparse, urljoin, unquote, quote_plus, quote
from bs4 import BeautifulSoup
from .helper import call_function_from_gitlab_module
from .utils import clean_text_for_indexing, is_document_url, extract_path, extract_webpart_content
import re

class SharepointDataSourceService:
    def __init__(self, configs, gitlab_module_details):
        """
        Initialize the SharePoint crawler with authentication details.
        
        Args:
            tenant_id (str): Azure AD tenant ID
            client_id (str): Azure AD application client ID
            client_secret (str): Azure AD application client secret
            gitlab_url (str): GitLab URL
            gitlab_project_id (str): GitLab project ID
            gitlab_access_token (str): GitLab access token
        """
        self.configs = configs
        self.tenant_id = configs.tenant_id
        self.client_id = configs.client_id
        self.client_secret = configs.client_secret
        self.gitlab_url = gitlab_module_details.gitlab_url
        self.gitlab_project_id = gitlab_module_details.project_id
        self.gitlab_access_token = gitlab_module_details.access_token
        self.access_token = None
        self.site_id_cache = {}
        self.visited_urls = set()
        self.document_data = {}
        self.max_recursive_depth = 3  
        self.current_recursive_depth = 0
        
        # State management for delta tracking
        self.state_data = {}
        self.change_log = []  # For tracking errors and events
        
    def get_access_token(self):
        """Get Microsoft Graph API access token using client credentials flow."""

        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        
        payload = {
            'client_id': self.client_id,
            'scope': 'https://graph.microsoft.com/.default',
            'client_secret': self.client_secret,
            'grant_type': 'client_credentials'
        }
        
        response = requests.post(token_url, data=payload)
        response.raise_for_status()
        
        token_data = response.json()
        self.access_token = token_data['access_token']
        return self.access_token
    
    def get_headers(self):
        """Get the HTTP headers with access token for Graph API requests."""

        if not self.access_token:
            self.get_access_token()
            
        return {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }

    def fetch_json(self, url, headers):
        resp = requests.get(url, headers=headers)
        resp.raise_for_status()
        return resp.json()
    
    def track_document(self, drive_item_url, document_url):
        """
        Track changes to a specific document in SharePoint using delta token.
        
        Args:
            drive_item_url (str): The URL of the SharePoint drive item.
            
        Returns:
            dict: Information about the document changes with status being one of:
                'created', 'modified', 'deleted', or 'stale'
        """
        try:
            # Construct delta URL
            delta_url = f"{drive_item_url}/delta"
            
            doc_exists_in_state = document_url in self.state_data
            
            # If we have a delta token, use it
            if doc_exists_in_state and "document_delta_token" in self.state_data[document_url]:
                delta_url = self.state_data[document_url]["document_delta_token"]
                print(f"Using existing delta token for {document_url}")
            else:
                print(f"No delta token found for {document_url}, using base delta URL")
            
            headers = self.get_headers()
            response = requests.get(delta_url, headers=headers)
            
            # Check for 404 - document may have been deleted
            if response.status_code == 404:
                print(f"Document at {drive_item_url} returned 404 - likely deleted")
                if doc_exists_in_state:
                    # Only mark as deleted if we had it before
                    deleted_data = {
                        'status': 'deleted',
                        'type': 'document',
                        'sourceUrl': document_url
                    }
                    del self.state_data[document_url]
                    return deleted_data
                
            # Handle other error responses
            if response.status_code != 200:
                print(f"Error tracking document {drive_item_url}: {response.text}")
                return None
            
            response_data = response.json()
            changes = None

            if doc_exists_in_state and 'value' in response_data and len(response_data['value']) >0:
                # Check if the document has been modified
                changes = {
                    'status': 'modified',
                    'type': 'document',
                    'sourceUrl': document_url
                }
            else:
                # If no changes, mark as stale
                changes = {
                    'status': 'stale',
                    'type': 'document',
                    'sourceUrl': document_url
                }
                print(f"No changes detected for {document_url}")

            if not doc_exists_in_state:
                # status is 'created' if it's a new document
                changes['status'] = 'created'
            
            # Save the delta token for next time
            if '@odata.deltaLink' in response_data:
                if document_url not in self.state_data:
                    self.state_data[document_url] = {}
                
                self.state_data[document_url]['document_delta_token'] = response_data['@odata.deltaLink']
                print(f"Saved new delta token for {document_url}")
            
            return changes
            
        except Exception as e:
            print(f"Error in track_document for {drive_item_url}: {str(e)}")
            self.change_log.append({
                "timestamp": datetime.now().isoformat(),
                "type": "error",
                "url": drive_item_url,
                "message": str(e)
            })
            return None

    def get_site_id_from_url(self, sharepoint_url):
        """
        Extract site ID from a SharePoint URL.

        Args:
            sharepoint_url (str): The SharePoint URL

        Returns:
            str: The site ID
        """
        if sharepoint_url in self.site_id_cache:
            return self.site_id_cache[sharepoint_url]
        
        parsed_url = urlparse(sharepoint_url)
        hostname = parsed_url.netloc
        path_parts = parsed_url.path.strip('/').split('/')

        if len(path_parts) >= 2:
            # For teams sites: /teams/team-name
            if path_parts[0] == 'teams' and len(path_parts) >= 2:
                site_path = f"/teams/{path_parts[1]}"
                url = f"https://graph.microsoft.com/v1.0/sites/{hostname}:{site_path}"
                response = requests.get(url, headers=self.get_headers())
                
                if response.status_code == 200:
                    site_data = response.json()
                    site_id = site_data['id']
                    self.site_id_cache[sharepoint_url] = site_id
                    return site_id
            
            # For regular sites: /sites/site-name
            elif path_parts[0] == 'sites' and len(path_parts) >= 2:
                site_path = f"/sites/{path_parts[1]}"
                url = f"https://graph.microsoft.com/v1.0/sites/{hostname}:{site_path}"
                response = requests.get(url, headers=self.get_headers())
                
                if response.status_code == 200:
                    site_data = response.json()
                    site_id = site_data['id']
                    self.site_id_cache[sharepoint_url] = site_id
                    return site_id
        
        raise Exception(f"Failed to get site ID: {response.text}")
    
    def get_page_id_from_url(self, site_id, page_url, access_token):
        """
        Get the page ID from a SharePoint page URL.

        Args:
            site_id (str): The site ID from SharePoint.
            page_url (str): The URL of the SharePoint page.
            access_token (str): A valid Microsoft Graph access token.

        Returns:
            str: The page ID (GUID) of the SharePoint page.
        """
        filename = os.path.basename(urlparse(page_url).path)
        filename = unquote(filename)
        safe_filename = filename.replace("'", "''")  
        filter_clause = f"name eq '{safe_filename}'"
        encoded_filter = quote_plus(filter_clause) 

        query_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/pages?$filter={encoded_filter}"

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        previous_page_data = self.state_data[page_url] if page_url in self.state_data else None

        while query_url:
            response = requests.get(query_url, headers=headers)
            if response.status_code != 200:
                raise Exception(f"Failed to fetch pages: {response.text}")

            data = response.json()
            for page in data.get("value", []):
                if page.get("name", "").lower() == filename.lower():
                    if previous_page_data:
                        # Check if the page has been modified since last crawl
                        if previous_page_data.get("last_modified") != page.get('lastModifiedDateTime'):
                            self.state_data[page_url] = {
                                "last_modified": page.get('lastModifiedDateTime'),
                                "page_id": page.get("id"),
                                "page_url": page_url
                            }
                            return page.get("id"), True
                        else:
                            # No changes detected
                            return page.get("id"), False
                    else:
                        # First time crawling this page
                        self.state_data[page_url] = {
                            "last_modified": page.get('lastModifiedDateTime'),
                            "page_id": page.get("id"),
                            "page_url": page_url
                        }
                        return page.get("id"), True
            query_url = data.get("@odata.nextLink")
        
        if previous_page_data:
            self.document_data[page_url] = {
                'type': 'page',
                'title': filename,
                'content': None,
                'sourceUrl': page_url,
                'links': [],
                'changeStatus': 'deleted'  # Default to deleted if not found
            }

        return None, None  # No page found

    def get_sharepoint_page_with_canvas(self, site_id, page_id, access_token):
        """
        Calls Microsoft Graph API to get a SharePoint modern page with canvasLayout expanded.

        Args:
            site_id (str): The site ID from SharePoint.
            page_id (str): The page ID (GUID) of the SharePoint page.
            access_token (str): A valid Microsoft Graph access token.

        Returns:
            dict: JSON response of the page with canvasLayout, or None if request fails.
        """
        try:
            url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/pages/{page_id}/microsoft.graph.sitePage?$expand=canvasLayout"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            }

            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                return response.json()
            else:
                print(f"Failed to fetch page. Status: {response.status_code}, Msg: {response.text}")
                return None
        except Exception as e:
            print(f"Error fetching page: {str(e)}")
            return None
    def extract_sharepoint_links_from_canvas_layout(self, canvas_layout, base_url=None):
        """
        Extract SharePoint links from canvasLayout (both innerHtml and serverProcessedContent.links).

        Args:
            canvas_layout (dict): The canvasLayout object from the Graph API page response.
            base_url (str): Optional base URL (e.g., https://presidio.sharepoint.com)

        Returns:
            list of str: Unique list of SharePoint links.
        """
        links = set()
        sections = canvas_layout.get("horizontalSections", [])[:]
        if "verticalSection" in canvas_layout:
            vertical = canvas_layout["verticalSection"]
            if "columns" in vertical:
                sections.append(vertical)
        if "verticalSection" in canvas_layout:
            sections.append(canvas_layout["verticalSection"])

        for section in sections:
            for column in section.get("columns", []):
                for webpart in column.get("webparts", []):
                    html = webpart.get("innerHtml", "")
                    if html:
                        soup = BeautifulSoup(html, "html.parser")
                        for a in soup.find_all("a", href=True):
                            href = a["href"]
                            if any(x in href for x in ["sharepoint.com", "/sites/", "/teams/"]):
                                full_url = urljoin(base_url, href) if base_url else href
                                links.add(full_url)

                    server_content = webpart.get("data", {}).get("serverProcessedContent", {})
                    for link_obj in server_content.get("links", []):
                        href = link_obj.get("value", "")
                        if any(x in href for x in ["sharepoint.com", "/sites/", "/teams/"]):
                            full_url = urljoin(base_url, href) if base_url else href
                            links.add(full_url)
        return list(links)

    def extract_sharepoint_links_from_document(self, document_content, base_url=None):
        """
        Extract SharePoint links from document content.

        Args:
            document_content (str): The text content of the document.
            base_url (str): Optional base URL (e.g., https://presidio.sharepoint.com)

        Returns:
            list of str: Unique list of SharePoint links found in the document.
        """
        links = set()

        # Step 1: Fix multiline/broken SharePoint URLs
        def fix_multiline_urls(text):
            return re.sub(
                r'https?://(?:[^\s\n]|(?:\n[^\s]))+',
                lambda m: m.group(0).replace('\n', ''),
                text
            )

        fixed_content = fix_multiline_urls(document_content)

        # Step 2: Define patterns for full and relative SharePoint URLs
        sharepoint_patterns = [
            r'https?://[^/]+\.sharepoint\.com/[^\s"\'\)\>]+',  # Absolute SharePoint URLs
            r'/sites/[^\s"\'\)\>]+',                            # Relative site paths
            r'/teams/[^\s"\'\)\>]+'                             # Teams site paths
        ]

        # Step 3: Extract and normalize links
        for pattern in sharepoint_patterns:
            matches = re.finditer(pattern, fixed_content)
            for match in matches:
                href = match.group(0)
                print("Matched raw link:", href)  # ✅ Debug output

                # Clean trailing punctuation
                href = re.sub(r'[.,;:"\'\)\>]+$', '', href)

                # Convert relative to absolute if needed
                if href.startswith('/') and base_url:
                    full_url = urljoin(base_url, href)
                else:
                    full_url = href

                links.add(full_url)

        return list(links)

    def get_document_content(self, site_id, document_url):        
        """
        Get the document content from a SharePoint document URL.

        Args:
            site_id (str): The site ID from SharePoint.
            document_url (str): The URL of the SharePoint document.

        Returns:
            dict: Document content including title, content, source URL, and access permissions.
        """
        path = extract_path(document_url)
        filename = os.path.basename(path)
        
        # 1. Get all lists
        list_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists"
        response = requests.get(list_url, headers=self.get_headers())
        response.raise_for_status()
        lists = response.json().get('value', [])
        
        for lst in lists:
            list_id = lst['id']
            # 2. Expand list items
            items_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/items?$expand=fields"
            response = requests.get(items_url, headers=self.get_headers())
            if response.status_code != 200:
                continue
            items = response.json().get('value', [])
            
            for item in items:
                fields = item.get('fields', {})
                file_leaf = fields.get('FileLeafRef', '')
                if filename.strip().lower() == file_leaf.strip().lower():
                    # 3. Get driveItem metadata to extract download URL
                    item_id = item['id']
                    drive_item_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/items/{item_id}/driveItem"
                    response = requests.get(drive_item_url, headers=self.get_headers())
                    if response.status_code != 200:
                        continue
                    drive_item = response.json()
                    
                    # NEW: Track document changes before getting content
                    document_changes = self.track_document(drive_item_url, document_url)
                    if document_changes and document_changes.get('status') == 'deleted':
                        print(f"Document {document_url} has been deleted ")
                        return None
                    
                    download_url = drive_item.get('@microsoft.graph.downloadUrl')
                    if download_url:
                        download_response = requests.get(download_url)
                        if download_response.status_code == 200:
                            file_extension = os.path.splitext(filename)[1].lower()
                            content_type = mimetypes.guess_type(filename)[0]
                            content = download_response.content

                            text = None
                            try:
                                extracted_text = call_function_from_gitlab_module(
                                    file=content,
                                    file_type=file_extension[1:], 
                                    gitlab_url=self.gitlab_url,
                                    project_id=self.gitlab_project_id,
                                    access_token=self.gitlab_access_token
                                )
                                # Check if extracted_text is None or empty before accessing index
                                if extracted_text and isinstance(extracted_text, (list, tuple)):
                                    text = clean_text_for_indexing(extracted_text[0])
                                elif extracted_text:
                                    text = clean_text_for_indexing(extracted_text)
                            except Exception as e:
                                print(f"[GitLab extraction failed] {e}")
                                text = None
                            
                            # Get permissions for this document
                            permissions = self.get_document_permissions(site_id, document_url)
                            
                            if text is not None:
                                # Extract SharePoint links from the document content
                                sharepoint_links = self.extract_sharepoint_links_from_document(
                                    text, 
                                    base_url=os.path.dirname(document_url)
                                )
                                
                                # Process found links if we're not at max depth yet
                                if sharepoint_links and self.current_recursive_depth < self.max_recursive_depth:
                                    for link in sharepoint_links:
                                        if link not in self.visited_urls:
                                            self.get_sharepoint_data(link, self.max_recursive_depth, self.state_data,self.current_recursive_depth + 1)
                                
                                change_status = None
                                if document_changes:
                                    change_status = document_changes.get('status')
                                    
                                return {
                                    'type': 'document',
                                    'subtype': file_extension[1:] if file_extension else 'unknown',
                                    'title': filename,
                                    'content': text,
                                    'contentType': content_type,
                                    'sourceUrl': document_url,
                                    'permissions': permissions,
                                    'links': sharepoint_links,
                                    'changeStatus': change_status  # Add change status to the result
                                }
        return None
    
    def extract_all_text_from_page(self, response_json):
        """
        Extracts all meaningful text from a SharePoint page JSON returned by Graph API.

        Args:
            response_json (dict): The full response JSON from Graph API for a SharePoint page.

        Returns:
            str: Concatenated plain text extracted from the page.
        """
        extracted_text = []

        description = response_json.get("description")
        if description:
            extracted_text.append(description)

        extracted_text.append(response_json.get("titleArea", {}).get("title", ""))
        canvas_layout = response_json.get("canvasLayout", {})
        
        for section in canvas_layout.get("horizontalSections", []):
            for column in section.get("columns", []):
                for webpart in column.get("webparts", []):
                    extract_webpart_content(webpart, extracted_text)
        
        vertical_section = canvas_layout.get("verticalSection", {})
        for webpart in vertical_section.get("webparts", []):
            extract_webpart_content(webpart, extracted_text)
        
        for section in canvas_layout.get("verticalSections", []):
            for webpart in section.get("webparts", []):
                extract_webpart_content(webpart, extracted_text)

        return clean_text_for_indexing("\n".join(extracted_text))

    def get_news_links_from_canvas(self, canvas_layout, site_id, current_depth, max_depth):
        """"
        Get news links from the canvas layout of a SharePoint page.

        Args:
            canvas_layout (dict): The canvas layout of the SharePoint page.
            site_id (str): The site ID from SharePoint.
            current_depth (int): The current depth of recursion.
            max_depth (int): The maximum depth for recursion.

        Returns:
            list: List of news links found in the canvas layout.
        """
        links = []
        headers = self.get_headers()

        sections = canvas_layout.get("horizontalSections", [])

        for section in sections:
            if not section or not isinstance(section, dict):
                continue
            for column in section.get("columns", []):
                for webpart in column.get("webparts", []):
                    if webpart.get("webPartType") == "8c88f208-6c77-4bdb-86a0-0c47b4316588":
                        filters = webpart.get("data", {}).get("properties", {}).get("filters", [])
                        for f in filters:
                            value = f.get("value")
                            if value:
                                encoded_filter = quote(f"contains(title,'{value}')")
                                query_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/pages?$filter={encoded_filter}"
                                while query_url:
                                    resp = requests.get(query_url, headers=headers)
                                    if resp.status_code == 200:
                                        data = resp.json()
                                        results = data.get("value", [])
                                        for r in results:
                                            url = r.get("webUrl")
                                            page_id = r.get("id")
                                            if url and page_id:
                                                links.append(url)
                                                if current_depth + 1 <= max_depth and url not in self.visited_urls:
                                                    response_json = self.get_sharepoint_page_with_canvas(site_id, page_id, self.access_token)
                                                    if response_json:
                                                        self.visited_urls.add(url)
                                                        self.process_page(url, response_json, site_id, current_depth + 1, max_depth)
                                        query_url = data.get("@odata.nextLink")
                                    else:
                                        print(f"Failed news query: {resp.status_code} {resp.text}")
                                        break
        return links

    def process_page(self, page_url, response_json, site_id, current_depth, max_depth):
        """
        Process a SharePoint page JSON response and extract links, text, and permissions.

        Args:
            page_url (str): The URL of the SharePoint page.
            response_json (dict): The JSON response from Graph API for the page.
            site_id (str): The site ID from SharePoint.
            current_depth (int): The current depth of recursion.
            max_depth (int): The maximum depth for recursion.

        Returns:
            None
        """
        base_url = response_json.get("webUrl")
        canvas = response_json.get("canvasLayout", {})
        self.get_news_links_from_canvas(canvas, site_id, current_depth, max_depth)
        links = self.extract_sharepoint_links_from_canvas_layout(canvas, base_url)
        page_text = self.extract_all_text_from_page(response_json)

        self.document_data[page_url] = {
            'type': 'page',
            'title': response_json.get("name", ""),
            'content': page_text,
            'sourceUrl': page_url,
            'links': links,
            'changeStatus': 'modified' if page_url in self.state_data else 'created'
        }
        if current_depth <= max_depth:
            for link in links:
                if link not in self.visited_urls:
                    self.get_sharepoint_data(link, max_depth, self.state_data,current_depth + 1)
                    if "/SitePages/" in link or link.endswith(".aspx"):
                        self.get_sharepoint_data(link, max_depth, self.state_data,current_depth + 1)
                    elif is_document_url(link):  # Also crawl document links
                        self.get_sharepoint_data(link, max_depth, self.state_data,current_depth + 1)
                    else:
                        print(f"Skipping non-page, non-document link: {link}")
    

    def crawl_folders(self, drive_id, headers, folder_id=None, path=""):
        if folder_id:
            url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}/children"
        else:
            url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root/children"

        while url:
            data = self.fetch_json(url, headers)
            for item in data.get("value", []):
                item_path = f"{path}/{item['name']}".lstrip("/")
                if "folder" in item:
                    self.crawl_folders(drive_id, headers, item["id"], item_path)
                elif "file" in item:
                    self.get_sharepoint_data(item.get("webUrl"), self.max_recursive_depth, self.state_data, self.current_recursive_depth)
            url = data.get("@odata.nextLink")
    
    def download_lists(self, site_id, headers):
        lists_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists"
        lists_data = self.fetch_json(lists_url, headers)

        for lst in lists_data.get("value", []):
            list_name = unquote(lst["name"])
            list_id = lst["id"]
            if list_name == "wte" or list_name == "Shared Documents":
                continue
            print(f"Downloading list: {list_name}")

            items = []
            items_url = (
                f"https://graph.microsoft.com/v1.0/sites/{site_id}"
                f"/lists/{list_id}/items?expand=fields"
            )
            while items_url:
                page = self.fetch_json(items_url, headers)
                items.extend(page.get("value", []))
                items_url = page.get("@odata.nextLink")
    
    def get_sharepoint_data(self, start_url, max_depth=3, state=None, current_depth=0):
        """"
        Crawl SharePoint site for documents and pages with their permissions.
        Also manages state for delta tracking of document changes.

        Args:
            start_url (str): The starting URL to crawl.
            max_depth (int): The maximum depth for crawling.
            current_depth (int): The current depth of recursion.
            state_file_path (str): Path to the state file for delta tokens.

        Returns:
            list: List of documents and pages found during the crawl.
        """
        if current_depth > max_depth or start_url in self.visited_urls:
            return
        
        # Store these values for use in other methods
        self.max_recursive_depth = max_depth
        self.current_recursive_depth = current_depth
        if state and start_url in state:
            self.state_data[start_url] = state[start_url] or {}
        
        self.visited_urls.add(start_url)
        
        # Check if this is the first crawl for this URL
        first_time_crawl = start_url not in self.state_data
        if first_time_crawl:
            print(f"First time crawling {start_url}")
        else:
            print(f"Found existing state for {start_url}")

        try:
            site_id = self.get_site_id_from_url(start_url)

            if is_document_url(start_url):
                doc_data = self.get_document_content(site_id, start_url)
                if doc_data:
                    self.document_data[start_url] = {
                        'content': doc_data.get('content'),
                        'type': doc_data.get('type'),
                        'title': doc_data.get('title'),
                        'sourceUrl': doc_data.get('sourceUrl'),
                        'permissions': doc_data.get('permissions', {'groups': [], 'users': []}),
                        'links': doc_data.get('links', []),
                        'changeStatus': doc_data.get('changeStatus')
                    }
                elif start_url in self.state_data:
                    # If we have a delta token but no document data, mark as deleted
                    self.document_data[start_url] = {
                        'type': 'document',
                        'title': os.path.basename(urlparse(start_url).path),
                        'content': None,
                        'sourceUrl': start_url,
                        'links': [],
                        'changeStatus': 'deleted'
                    }
                    del self.state_data[start_url]
            else:
                self.access_token = self.get_access_token()
                
                # Process page documents and lists
                if first_time_crawl:
                    try:
                        headers = self.get_headers()
                        drives = requests.get(
                            f"https://graph.microsoft.com/v1.0/sites/{site_id}/drives",
                            headers=headers
                        ).json().get("value", [])

                        for drive in drives:
                            lib_name = unquote(drive["name"])
                            lib_id = drive["id"]
                            self.crawl_folders(lib_id, headers, path=lib_name)
                        
                        self.download_lists(site_id, headers)
                    except Exception as e:
                        print(f"Error processing page documents {start_url}: {str(e)}")

                try:
                    page_id, isModified = self.get_page_id_from_url(site_id, start_url, self.access_token)
                    if isModified:
                        response_json = self.get_sharepoint_page_with_canvas(site_id, page_id, self.access_token)
                    else:
                        response_json = {}
                        self.document_data[start_url] = {
                            'type': 'page',
                            'title': os.path.basename(urlparse(start_url).path),
                            'content': None,
                            'sourceUrl': start_url,
                            'links': [],
                            'changeStatus': 'stale'
                        }
                    
                    if response_json:
                        # Process the page
                        self.process_page(start_url, response_json, site_id, current_depth, max_depth)
                        
                except Exception as e:
                    print(f"Error processing page {start_url}: {str(e)}")
                    # Store minimal information about the page
                    self.document_data[start_url] = {
                        'type': 'page',
                        'title': os.path.basename(urlparse(start_url).path),
                        'content': f"Failed to fetch page content: {str(e)}",
                        'sourceUrl': start_url,
                        'links': [],
                        'changeStatus': 'error'
                    }
            return list(self.document_data.values()), self.state_data.get(start_url, {})

        except Exception as e:
            print(f"Error crawling {start_url}: {str(e)}")
            self.change_log.append({
                "timestamp": datetime.now().isoformat(),
                "type": "error",
                "url": start_url,
                "message": str(e)
            })

    def _extract_permission_identities(self, permission_data, permissions_dict):
        """
        Extract group and user identities from permission data.
        
        Args:
            permission_data (list): List of permission objects from Graph API
            permissions_dict (dict): Dictionary to populate with groups and users
            
        Returns:
            None (modifies permissions_dict in place)
        """
        for perm in permission_data:
            grant_to = perm.get('grantedTo', {})
            
            # Check if it's a group
            if 'group' in grant_to:
                group_info = grant_to['group']
                group = {
                    'id': group_info.get('id'),
                    'name': group_info.get('displayName', 'Unknown Group')
                }
                if group not in permissions_dict['groups']:
                    permissions_dict['groups'].append(group)
            
            # Check if it's a user
            elif 'user' in grant_to:
                user_info = grant_to['user']
                user = {
                    'id': user_info.get('id'),
                    'email': user_info.get('email', 'Unknown'),
                    'name': user_info.get('displayName', 'Unknown User')
                }
                if user not in permissions_dict['users']:
                    permissions_dict['users'].append(user)
                    
            # If we have a link permission (e.g., "anyone with the link")
            elif perm.get('link', {}).get('scope') == 'anonymous':
                anon_access = {
                    'id': 'anonymous',
                    'name': 'Anyone with the link'
                }
                if anon_access not in permissions_dict['groups']:
                    permissions_dict['groups'].append(anon_access)
                    
            # If we have a direct inheritance from the site or parent
            elif perm.get('inheritedFrom', {}).get('site'):
                site_inherit = {
                    'id': 'site_inheritance',
                    'name': 'Inherited from site permissions'
                }
                if site_inherit not in permissions_dict['groups']:
                    permissions_dict['groups'].append(site_inherit)

    # Handler for document permissions
    def get_document_permissions(self, site_id, document_url):
        """
        Get permissions for a SharePoint document.
        
        Args:
            site_id (str): The site ID from SharePoint.
            document_url (str): The URL of the SharePoint document.
            
        Returns:
            dict: Dict containing 'groups' and 'users' who have access to the document.
        """
        path = extract_path(document_url)
        filename = os.path.basename(path)
        permissions = {
            'groups': [],
            'users': []
        }
        
        # First try direct document permission (if we can get the driveItem)
        try:
            # Get DriveItem ID first
            drive_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:/{urllib.parse.quote(path)}"
            response = requests.get(drive_url, headers=self.get_headers())
            
            if response.status_code == 200:
                drive_item = response.json()
                item_id = drive_item.get('id')
                
                if item_id:
                    perms_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/items/{item_id}/permissions"
                    response = requests.get(perms_url, headers=self.get_headers())
                    
                    if response.status_code == 200:
                        permission_data = response.json().get('value', [])
                        self._extract_permission_identities(permission_data, permissions)
                        return permissions
        except Exception as e:
            print(f"Error getting direct document permissions: {str(e)}")
        
        # If direct permissions fail, try looking at the list item
        try:
            # Find document in lists
            list_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists"
            response = requests.get(list_url, headers=self.get_headers())
            
            if response.status_code == 200:
                lists = response.json().get('value', [])
                
                for lst in lists:
                    list_id = lst['id']
                    # Expand list items
                    items_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/items?$expand=fields"
                    response = requests.get(items_url, headers=self.get_headers())
                    
                    if response.status_code != 200:
                        continue
                        
                    items = response.json().get('value', [])
                    
                    for item in items:
                        fields = item.get('fields', {})
                        file_leaf = fields.get('FileLeafRef', '')
                        
                        if filename.strip().lower() == file_leaf.strip().lower():
                            item_id = item['id']
                            
                            # Get permissions for this list item
                            url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/items/{item_id}/driveItem/permissions"
                            response = requests.get(url, headers=self.get_headers())
                            
                            if response.status_code == 200:
                                permission_data = response.json().get('value', [])
                                self._extract_permission_identities(permission_data, permissions)
                                return permissions
        except Exception as e:
            print(f"Error getting list item permissions: {str(e)}")
        
        # Return empty permissions if we couldn't find any
        return permissions