import asyncio
from typing import Dict, List, Optional, Tuple
import aiohttp
from bs4 import BeautifulSoup
from atlassian import Confluence

class ConfluenceDataSourceService():
    def __init__(self,config):
        self.config = config
        self.auth = aiohttp.BasicAuth(config.username, config.api_token)
        self.confluence = Confluence(
            url=config.base_url,
            username=config.username,
            password=config.api_token
        )
        
    async def get_page_content(self, page_id: str, session: aiohttp.ClientSession) -> Dict[str, List[Dict[str,bytes]]]:
        url = f"{self.config.base_url}/rest/api/content/{page_id}?expand=body.storage"
        async with session.get(url, auth=self.auth) as response:
            if response.status == 200:
                page_data = await response.json()
                html_content = page_data["body"]["storage"]["value"]
                soup = BeautifulSoup(html_content, "html.parser")
                plain_text = soup.get_text()
                
                attachments = await self.get_attachments(page_id, session)
                files = []

                for attachment in attachments:
                    file_name = attachment["title"]
                    file_url = attachment["_links"]["download"]
                    file_extension = file_name.split('.')[-1].lower()
                    if (file_extension in ["pdf", "docx", "xlsx", "txt", "csv", "log", "zip"]):
                        file_data = await self.get_attachment_content(
                            f"{self.config.base_url}{file_url}", 
                            session
                        )
                        files.append({"extension": file_extension, "file": file_data})

                
                return {
                    "text": plain_text,
                    "files": files
                }
            else:
                error_text = await response.text()
                print(f"Error: {response.status}, {error_text}")
                return None
   
    async def get_pages_from_space(self, space_key: str) -> List[Dict[str, List[bytes]]]:
        pages = self.confluence.get_all_pages_from_space(space_key, start=0, limit=50)
        page_ids = [page['id'] for page in pages]
        async with aiohttp.ClientSession() as session:
            data = [self.get_page_content(page_id, session) for page_id in page_ids]
            results = await asyncio.gather(*data)
            
            return results
     
    async def get_attachments(self, page_id: str, session: aiohttp.ClientSession) -> List[dict]:
        """Fetches attachments from a Confluence page asynchronously"""
        url = f"{self.config.base_url}/rest/api/content/{page_id}/child/attachment"
        
        async with session.get(url, auth=self.auth) as response:
            if response.status == 200:
                data = await response.json()
                return data.get("results", [])
            return []
    
    async def get_attachment_content(self, attachment_url: str, session: aiohttp.ClientSession) -> Optional[bytes]:
        """Downloads the attachment file asynchronously"""
        async with session.get(attachment_url, auth=self.auth) as response:
            if response.status == 200:
                return await response.read()
            return None
        
    async def get_confluence_data(self) -> List[Dict[str, List[bytes]]]:
        return await self.get_pages_from_space(self.config.space_key)

    