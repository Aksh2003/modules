import requests
import os
import mimetypes
from urllib.parse import urlparse, urljoin, unquote, quote_plus, quote
from bs4 import BeautifulSoup
from .helper import call_function_from_gitlab_module
from .utils import clean_text_for_indexing, is_document_url, extract_path, extract_webpart_content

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

        while query_url:
            response = requests.get(query_url, headers=headers)
            if response.status_code != 200:
                raise Exception(f"Failed to fetch pages: {response.text}")

            data = response.json()
            for page in data.get("value", []):
                if page.get("name", "").lower() == filename.lower():
                    return page.get("id")
            query_url = data.get("@odata.nextLink")

        raise Exception(f"Page ID not found for filename: {filename}")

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

    def get_document_content(self, site_id, document_url):        
        """
        Get the document content from a SharePoint document URL.

        Args:
            site_id (str): The site ID from SharePoint.
            document_url (str): The URL of the SharePoint document.

        Returns:
            dict: Document content including title, content, and source URL.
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
                            
                            if text is not None:
                                return {
                                    'type': 'document',
                                    'subtype': file_extension[1:] if file_extension else 'unknown',
                                    'title': filename,
                                    'content': text,
                                    'contentType': content_type,
                                    'sourceUrl': document_url
                                }
    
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
        Process a SharePoint page JSON response and extract links and text.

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
            'sourceUrl': page_url
        }
        if current_depth <= max_depth:
            for link in links:
                if link not in self.visited_urls:
                    if "/SitePages/" in link or link.endswith(".aspx"):
                        self.get_sharepoint_data(link, max_depth, current_depth + 1)
                    else:
                        print(f"Skipping non-page link: {link}")
    
    def get_sharepoint_data(self, start_url, max_depth=3, current_depth=0):
        """"
        Crawl SharePoint site for documents and pages.

        Args:
            start_url (str): The starting URL to crawl.
            max_depth (int): The maximum depth for crawling.
            current_depth (int): The current depth of recursion.

        Returns:
            list: List of documents and pages found during the crawl.
        """
        if current_depth > max_depth or start_url in self.visited_urls:
            return

        print(f"Crawling {start_url} at depth {current_depth}")
        self.visited_urls.add(start_url)

        try:
            site_id = self.get_site_id_from_url(start_url)

            if is_document_url(start_url):
                doc_data = self.get_document_content(site_id, start_url)
                self.document_data[start_url] = {
                    'content': doc_data.get('content'),
                    'type': doc_data.get('type'),
                    'title': doc_data.get('title'),
                    'sourceUrl': doc_data.get('sourceUrl')
                }
            else:
                self.access_token = self.get_access_token()
                page_id = self.get_page_id_from_url(site_id, start_url, self.access_token)
                response_json = self.get_sharepoint_page_with_canvas(site_id, page_id, self.access_token)

                if response_json:
                    self.process_page(start_url, response_json, site_id, current_depth, max_depth)

            return list(self.document_data.values())

        except Exception as e:
            print(f"Error crawling {start_url}: {str(e)}")