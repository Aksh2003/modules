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
            return bool(parsed_url.scheme) and bool(parsed_url.netloc)
        except ValueError:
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
        """Process a single URL - equivalent to processing a single page in Confluence"""
        async with aiohttp.ClientSession() as session:
            return await self.get_page_content(url, session)
    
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
    