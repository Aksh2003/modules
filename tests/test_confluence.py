import pytest
import asyncio
import aiohttp
from unittest.mock import AsyncMock, patch, MagicMock
from bs4 import BeautifulSoup

# Adjust the import path as needed
from modules.confluence.presidio_confluence import ConfluenceDataSourceService

@pytest.fixture
def mock_config():
    """Create a mock configuration object"""
    class MockConfig:
        base_url = "https://your-company.atlassian.net"
        username = "test-user"
        api_token = "test-api-token"
        space_key = "TESTSPACE"
    
    return MockConfig()

@pytest.fixture
def confluence_service(mock_config):
    """Create a ConfluenceDataSourceService instance for testing"""
    return ConfluenceDataSourceService(mock_config)

@pytest.mark.asyncio
async def test_get_page_content_success():
    # Mock configuration
    mock_config = MagicMock()
    mock_config.base_url = "https://example.atlassian.net"
    mock_config.username = "test_user"
    mock_config.api_token = "test_token"
    
    # Create service instance
    service = ConfluenceDataSourceService(mock_config)
    
    # Create mock session
    mock_session = MagicMock(spec=aiohttp.ClientSession)
    
    # Mock responses
    mock_page_response = AsyncMock()
    mock_page_response.status = 200
    mock_page_response.json = AsyncMock(return_value={
        "body": {
            "storage": {
                "value": "<p>Test content</p>"
            }
        }
    })
    
    mock_attachments_response = AsyncMock()
    mock_attachments_response.status = 200
    mock_attachments_response.json = AsyncMock(return_value={
        "results": [
            {
                "title": "test.pdf",
                "_links": {
                    "download": "/download/test.pdf"
                }
            }
        ]
    })
    
    mock_attachment_content_response = AsyncMock()
    mock_attachment_content_response.status = 200
    mock_attachment_content_response.read = AsyncMock(return_value=b"test content")
    
    # Create context manager mocks
    class AsyncContextManagerMock:
        def __init__(self, mock_response):
            self.mock_response = mock_response
            
        async def __aenter__(self):
            return self.mock_response
            
        async def __aexit__(self, *args):
            pass
    
    # Configure session.get to return different context managers based on URL
    def get_context_manager(url, **kwargs):
        if "expand=body.storage" in url:
            return AsyncContextManagerMock(mock_page_response)
        elif "child/attachment" in url:
            return AsyncContextManagerMock(mock_attachments_response)
        elif "/download/" in url:
            return AsyncContextManagerMock(mock_attachment_content_response)
        
        # Default response for unexpected URLs
        default_response = AsyncMock()
        default_response.status = 404
        return AsyncContextManagerMock(default_response)
    
    mock_session.get = MagicMock(side_effect=get_context_manager)
    
    # Call the method
    result = await service.get_page_content("12345", mock_session)
    
    # Assertions
    assert result is not None
    assert "text" in result
    assert "Test content" in result["text"]
    assert "files" in result
    assert len(result["files"]) == 1
    assert result["files"][0]["extension"] == "pdf"
    assert result["files"][0]["file"] == b"test content"

@pytest.mark.asyncio
async def test_get_pages_from_space():
    """
    Test retrieving pages from a space
    """
    # Mock configuration
    mock_config = MagicMock()
    mock_config.base_url = "https://your-company.atlassian.net"
    mock_config.username = "test-user"
    mock_config.api_token = "test-api-token"
    mock_config.space_key = "TESTSPACE"
    
    # Create service instance
    service = ConfluenceDataSourceService(mock_config)
    
    # Mock Confluence get_all_pages_from_space
    with patch.object(service.confluence, 'get_all_pages_from_space', 
                      return_value=[{'id': 'page1'}, {'id': 'page2'}]):
        
        # Create a mock session
        mock_session = AsyncMock(spec=aiohttp.ClientSession)
        
        # Mock get_page_content to return predictable results
        with patch.object(service, 'get_page_content', 
                          side_effect=[
                              {"text": "Page 1 Content", "files": []},
                              {"text": "Page 2 Content", "files": []}
                          ]):
            
            # Call the method
            results = await service.get_pages_from_space("TESTSPACE")
            
            # Assertions
            assert isinstance(results, list), "Should return a list of pages"
            assert len(results) == 2, "Should return two pages"
            assert results[0]["text"] == "Page 1 Content"
            assert results[1]["text"] == "Page 2 Content"

@pytest.mark.asyncio
async def test_get_attachments():
    """
    Test retrieving attachments from a page
    """
    # Mock configuration
    mock_config = MagicMock()
    mock_config.base_url = "https://your-company.atlassian.net"
    
    # Create service instance
    service = ConfluenceDataSourceService(mock_config)
    
    # Create mock session
    mock_session = AsyncMock(spec=aiohttp.ClientSession)
    
    # Mock attachments response
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json.return_value = {
        "results": [
            {
                "title": "attachment1.pdf",
                "_links": {"download": "/download/attachment1.pdf"}
            },
            {
                "title": "attachment2.docx",
                "_links": {"download": "/download/attachment2.docx"}
            }
        ]
    }
    mock_session.get.return_value.__aenter__.return_value = mock_response
    
    # Call the method
    attachments = await service.get_attachments("test-page-id", mock_session)
    
    # Assertions
    assert isinstance(attachments, list), "Should return a list of attachments"
    assert len(attachments) == 2, "Should return two attachments"
    assert attachments[0]["title"] == "attachment1.pdf"
    assert attachments[1]["title"] == "attachment2.docx"

@pytest.mark.asyncio
async def test_get_attachment_content():
    """
    Test downloading attachment content
    """
    # Mock configuration
    mock_config = MagicMock()
    mock_config.base_url = "https://your-company.atlassian.net"
    
    # Create service instance
    service = ConfluenceDataSourceService(mock_config)
    
    # Create mock session
    mock_session = AsyncMock(spec=aiohttp.ClientSession)
    
    # Mock attachment content response
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.read.return_value = b"Test Attachment Content"
    mock_session.get.return_value.__aenter__.return_value = mock_response
    
    # Call the method
    content = await service.get_attachment_content("/test-attachment", mock_session)
    
    # Assertions
    assert content == b"Test Attachment Content"

@pytest.mark.asyncio
async def test_error_handling_page_content():
    """
    Test error handling when fetching page content
    """
    # Mock configuration
    mock_config = MagicMock()
    mock_config.base_url = "https://your-company.atlassian.net"
    
    # Create service instance
    service = ConfluenceDataSourceService(mock_config)
    
    # Create mock session
    mock_session = AsyncMock(spec=aiohttp.ClientSession)
    
    # Mock error response
    mock_response = AsyncMock()
    mock_response.status = 404
    mock_response.text.return_value = "Page Not Found"
    mock_session.get.return_value.__aenter__.return_value = mock_response
    
    # Call the method and verify error handling
    result = await service.get_page_content("non-existent-page", mock_session)
    
    # Assertions
    assert result is None, "Should return None for failed requests"
