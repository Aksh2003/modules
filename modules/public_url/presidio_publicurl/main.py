
import asyncio
from urllib.parse import urljoin, urlparse
import aiohttp
from bs4 import BeautifulSoup
from typing import List, Optional, Dict, Tuple
import io
import os

class PresidioUrl:
    def __init__(self, config):
        self.config = config
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
    
    async def _extract_all_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract all links from the page"""
        print(f"Extracting links from base_url: {base_url}")
        links = []
        all_a_tags = soup.find_all("a", href=True)
        print(f"Found {len(all_a_tags)} anchor tags with href")
        
        for a_tag in all_a_tags:
            href = a_tag["href"]
            full_url = urljoin(base_url, href)
            print(f"Processing link: {href} -> {full_url}")
            
            # Only include links that are valid URLs and are different from the base URL
            if self.check_parsed_url(full_url) and full_url != base_url:
                links.append(full_url)
                print(f"Added valid link: {full_url}")
            else:
                print(f"Skipped invalid link: {full_url}")
        
        unique_links = list(set(links))  # Remove duplicates
        print(f"Final unique links count: {len(unique_links)}")
        return unique_links
    
    async def get_page_content(self, url: str, session: aiohttp.ClientSession) -> Optional[Dict]:
        """Fetch and parse the content of a URL"""
        try:
            if not self.check_parsed_url(url):
                print(f"Invalid URL: {url}")
                return None

            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    html_content = await response.text()
                    soup = BeautifulSoup(html_content, "html.parser")
                    
                    # Extract text content
                    for script in soup(["script", "style"]):
                        script.extract()
                    plain_text = soup.get_text(separator="\n").strip()
                    
                    # Extract attachments
                    attachments = await self._extract_file_links(soup, url)
                    files = []
                    
                    # Download files
                    for attachment in attachments:
                        file_url = attachment["url"]
                        file_name = attachment["title"]
                        file_extension = file_name.split(".")[-1].lower()
                        
                        if file_extension in ["pdf", "docx", "xlsx", "txt", "csv", "log"]:
                            file_data = await self._download_file(file_url, session)
                            if file_data:
                                files.append({
                                    "extension": file_extension,
                                    "file": file_data.getvalue()  # Convert BytesIO to bytes
                                })
                    
                    return {
                        "text": plain_text,
                        "files": files
                    }
                else:
                    print(f"Failed to fetch URL {url}: HTTP {response.status}")
                    return None
        except Exception as e:
            print(f"Error processing URL {url}: {str(e)}")
            return None
    
    def check_parsed_url(self, url: str) -> bool:
        """Validate URL format"""
        try:
            parsed_url = urlparse(url)
            is_valid = bool(parsed_url.scheme) and bool(parsed_url.netloc)
            print(f"URL validation for {url}: {is_valid}")
            return is_valid
        except ValueError:
            print(f"URL validation failed for {url}: ValueError")
            return False
    
    async def _extract_file_links(self, soup: BeautifulSoup, base_url: str) -> List[Dict]:
        """Extract links to potentially downloadable files"""
        attachments = []
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            full_url = urljoin(base_url, href)
            filename = os.path.basename(urlparse(full_url).path)
            
            if not filename or "." not in filename:
                continue
            
            attachments.append({
                "url": full_url,
                "title": filename,
                "_links": {"download": full_url}  # Match Confluence structure
            })
        
        return attachments
    
    async def _download_file(self, file_url: str, session: aiohttp.ClientSession) -> Optional[io.BytesIO]:
        """Download file and return it as BytesIO object"""
        try:
            if not self.check_parsed_url(file_url):
                print(f"Invalid URL: {file_url}")
                return None
            
            async with session.get(file_url, headers=self.headers) as response:
                if response.status == 200:
                    file_data = await response.read()
                    return io.BytesIO(file_data)
                else:
                    print(f"Failed to download file {file_url}: HTTP {response.status}")
                    return None
        except Exception as e:
            print(f"Error downloading file {file_url}: {str(e)}")
            return None
    
    async def get_single_url_data(self, url: str) -> Optional[Dict]:
        """Process a single URL and all its linked pages"""
        print(f"Starting get_single_url_data for URL: {url}")
        async with aiohttp.ClientSession() as session:
            # Get the main page content and HTML in one request
            print("Making single request to get page content and extract links...")
            async with session.get(url, headers=self.headers) as response:
                print(f"Request status: {response.status}")
                if response.status == 200:
                    html_content = await response.text()
                    soup = BeautifulSoup(html_content, "html.parser")
                    
                    # Extract text content
                    for script in soup(["script", "style"]):
                        script.extract()
                    plain_text = soup.get_text(separator="\n").strip()
                    
                    # Extract attachments
                    attachments = await self._extract_file_links(soup, url)
                    files = []
                    
                    # Download files
                    for attachment in attachments:
                        file_url = attachment["url"]
                        file_name = attachment["title"]
                        file_extension = file_name.split(".")[-1].lower()
                        
                        if file_extension in ["pdf", "docx", "xlsx", "txt", "csv", "log"]:
                            file_data = await self._download_file(file_url, session)
                            if file_data:
                                files.append({
                                    "extension": file_extension,
                                    "file": file_data.getvalue()  # Convert BytesIO to bytes
                                })
                    
                    # Extract all links from the same HTML content
                    all_links = await self._extract_all_links(soup, url)
                    print("links... - ", all_links)
                    
                    # Fetch content from all linked pages
                    linked_texts = []
                    if all_links:
                        print(f"Found {len(all_links)} links to process")
                        
                        # Process links in batches to avoid overwhelming the server
                        batch_size = 5
                        for i in range(0, len(all_links), batch_size):
                            batch = all_links[i:i + batch_size]
                            tasks = []
                            
                            for link_url in batch:
                                tasks.append(self._get_linked_page_text(link_url, session))
                            
                            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                            
                            for result in batch_results:
                                if isinstance(result, Exception):
                                    print(f"Error processing linked URL: {str(result)}")
                                elif result is not None:
                                    linked_texts.append(result)
                    
                    # Combine all text content
                    combined_text = plain_text
                    if linked_texts:
                        combined_text += "\n\n" + "\n\n".join(linked_texts)
                    
                    return {
                        "text": combined_text,
                        "files": files
                    }
                else:
                    print(f"Request failed with status: {response.status}")
                    return None
    
    async def _get_linked_page_text(self, url: str, session: aiohttp.ClientSession) -> Optional[str]:
        """Get plain text from a linked page"""
        try:
            if not self.check_parsed_url(url):
                return None
            
            async with session.get(url, headers=self.headers, timeout=10) as response:
                if response.status == 200:
                    html_content = await response.text()
                    soup = BeautifulSoup(html_content, "html.parser")
                    
                    # Remove script and style elements
                    for script in soup(["script", "style"]):
                        script.extract()
                    
                    # Extract plain text
                    plain_text = soup.get_text(separator="\n").strip()
                    
                    # Add URL as context
                    return f"Content from {url}:\n{plain_text}"
                else:
                    print(f"Failed to fetch linked URL {url}: HTTP {response.status}")
                    return None
        except Exception as e:
            print(f"Error processing linked URL {url}: {str(e)}")
            return None
    
    async def get_pages_from_urls(self, urls: List[str]) -> List[Dict]:
        """Process multiple URLs concurrently"""
        async with aiohttp.ClientSession() as session:
            tasks = [self.get_page_content(url, session) for url in urls]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Filter out exceptions and None values
            valid_results = []
            for result in results:
                if isinstance(result, Exception):
                    print(f"Error processing URL: {str(result)}")
                elif result is not None:
                    valid_results.append(result)
            
            return valid_results