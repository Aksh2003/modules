import pytest
from modules.sharepoint.presidio_sharepoint.utils import clean_text_for_indexing, is_document_url, extract_path, extract_webpart_content
from modules.sharepoint.presidio_sharepoint.main import SharepointDataSourceService
from unittest.mock import MagicMock, patch
import subprocess
import importlib.util
import types
from modules.sharepoint.presidio_sharepoint.helper import (
    GitlabModuleDetails, 
    install_and_import_from_gitlab,
    call_function_from_gitlab_module
)

class DummyConfig:
    tenant_id = "tenant123"
    client_id = "client123"
    client_secret = "secret123"

class DummyGitlabDetails:
    gitlab_url = "gitlab.com"
    project_id = "123"
    access_token = "xyz"

@pytest.fixture
def service():
    svc = SharepointDataSourceService(DummyConfig(), DummyGitlabDetails())
    svc.access_token = "dummy_token"
    return svc

# Utils.py Tests
def test_clean_text_for_indexing():
    raw = "Some\ttext\n\n\nwith  \fextra\nnewlines"
    result = clean_text_for_indexing(raw)
    assert "\f" not in result
    assert result.count("\n\n") == 1 
    assert result.startswith("Some text")
    assert result.endswith("newlines")

@pytest.mark.parametrize("url,expected", [
    ("https://example.com/file.pdf", True),
    ("https://example.com/view.aspx?id=%2Fdocs%2Ffile.docx", True),
    ("https://example.com/home", False)
])
def test_is_document_url(url, expected):
    assert is_document_url(url) == expected

def test_extract_path():
    url = "https://example.com/view.aspx?id=%2Fdocs%2Ffile.docx"
    assert extract_path(url) == "/docs/file.docx"
    
    url = "https://example.com/docs/file.docx"
    assert extract_path(url) == "/docs/file.docx"

def test_extract_webpart_content_scenarios(monkeypatch):
    webpart = {
        "innerHtml": "<div><p>Hello <b>World</b></p></div>",
        "data": {
            "title": "MyTitle",
            "description": "MyDesc",
            "properties": {
                "persons": [{"name": "John", "email": "john@example.com"}]
            },
            "serverProcessedContent": {
                "text": {"item1": "Some text"},
                "searchablePlainTexts": [
                    {"key": "persons[0].name", "value": "John Doe"},
                    {"key": "persons[0].email", "value": "alice@example.com"},
                    {"key": "title", "value": "Title Value"},
                    {"key": "unusual[0]pattern", "value": "Unusual Value"}
                ],
                "htmlStrings": {"item2": "<p>HTML Content</p>"}
            }
        }
    }
    
    results = []
    extract_webpart_content(webpart, results)
    assert any("Hello World" in t for t in results)
    assert any("Title: MyTitle" in t for t in results)
    assert any("John Doe" in t for t in results)
    assert any("HTML Content" in t for t in results)
    assert "Name: John Doe" in results
    assert "Email: alice@example.com" in results
    assert "Title: Title Value" in results
    assert "Unusual Value" in results
    
    # Test htmlStrings variants
    class MockSoup:
        def __init__(self, html_content, parser):
            self.html_content = html_content
        
        def get_text(self, separator=" ", strip=True):
            if isinstance(self.html_content, str):
                if "HTML in dictionary" in self.html_content:
                    return "HTML in dictionary"
                elif "Direct HTML" in self.html_content:
                    return "Direct HTML string"
                return "Extracted text"
            return "Unknown"
    
    monkeypatch.setattr("modules.sharepoint.presidio_sharepoint.utils.BeautifulSoup", MockSoup)
    
    # Test htmlStrings as dict
    webpart1 = {
        "data": {
            "serverProcessedContent": {
                "htmlStrings": {"item": "<p>HTML Content</p>"}
            }
        }
    }
    results1 = []
    extract_webpart_content(webpart1, results1)
    assert "Extracted text" in results1
    
    # Test htmlStrings as list with mixed types
    webpart2 = {
        "data": {
            "serverProcessedContent": {
                "htmlStrings": [
                    {"value": "<p>HTML in dictionary</p>"},
                    "<p>Direct HTML string</p>",
                    {"not_value_key": "ignored"},
                    None,
                    42
                ]
            }
        }
    }
    results2 = []
    extract_webpart_content(webpart2, results2)
    assert "HTML in dictionary" in results2
    assert "Direct HTML string" in results2
    assert len(results2) == 2
    
    # Test with empty/null values
    empty_webpart = {}
    empty_results = []
    extract_webpart_content(empty_webpart, empty_results)
    assert empty_results == []
    
    none_webpart = {
        "innerHtml": None,
        "data": {
            "title": None,
            "description": None,
            "properties": None,
            "serverProcessedContent": None
        }
    }
    none_results = []
    extract_webpart_content(none_webpart, none_results)
    assert none_results == []
    
    empty_processed = {
        "data": {
            "serverProcessedContent": {
                "text": {},
                "searchablePlainTexts": [],
                "htmlStrings": {}
            }
        }
    }
    empty_processed_results = []
    extract_webpart_content(empty_processed, empty_processed_results)
    assert empty_processed_results == []

# Helper.py Tests
def test_gitlab_module_details():
    details = GitlabModuleDetails("pkg", "url", "id", "token")
    assert details.package_name == "pkg"
    assert details.gitlab_url == "url"
    assert details.project_id == "id"
    assert details.access_token == "token"

def test_install_and_import_scenarios(monkeypatch):
    # Test with existing module
    dummy_spec = types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda module: None))
    monkeypatch.setattr("importlib.util.find_spec", lambda name: dummy_spec)
    monkeypatch.setattr("importlib.util.module_from_spec", lambda spec: "mock_module")
    details = GitlabModuleDetails("existing-pkg", "url", "id", "token")
    assert install_and_import_from_gitlab(details) == "mock_module"
    
    # Test successful installation
    find_spec_calls = [0]
    def mock_find_spec(name):
        find_spec_calls[0] += 1
        return None if find_spec_calls[0] == 1 else dummy_spec
        
    monkeypatch.setattr("importlib.util.find_spec", mock_find_spec)
    monkeypatch.setattr("subprocess.check_call", lambda *args, **kwargs: 0)
    monkeypatch.setattr("importlib.util.module_from_spec", lambda spec: "imported_module")
    
    details = GitlabModuleDetails("new-pkg", "gitlab.com", "1", "token")
    assert install_and_import_from_gitlab(details) == "imported_module"
    
    # Test pip install failure
    with patch('importlib.util.find_spec', return_value=None):
        with patch('subprocess.check_call', side_effect=subprocess.CalledProcessError(1, 'cmd')):
            details = GitlabModuleDetails("bad-pkg", "gitlab.com", "1", "token")
            assert install_and_import_from_gitlab(details) is None
    
    # Test module not importable after install
    monkeypatch.setattr("subprocess.check_call", lambda *args, **kwargs: 0)
    monkeypatch.setattr("importlib.util.find_spec", lambda name: None)
    
    printed_messages = []
    monkeypatch.setattr("builtins.print", lambda *args: printed_messages.append(" ".join(str(arg) for arg in args)))
    
    details = GitlabModuleDetails("not-importable-pkg", "gitlab.com", "1", "token")
    assert install_and_import_from_gitlab(details) is None
    assert any("installed but could not be imported" in msg for msg in printed_messages)
    
    # Test import error
    spec_mock = MagicMock()
    find_spec_calls = [0]
    
    def mock_find_spec2(name):
        find_spec_calls[0] += 1
        return None if find_spec_calls[0] == 1 else spec_mock
    
    monkeypatch.setattr("importlib.util.find_spec", mock_find_spec2)
    monkeypatch.setattr("subprocess.check_call", lambda *args, **kwargs: 0)
    
    mock_module = MagicMock()
    monkeypatch.setattr("importlib.util.module_from_spec", lambda spec: mock_module)
    
    spec_mock.loader = MagicMock()
    spec_mock.loader.exec_module = MagicMock(side_effect=ImportError("Failed to import module"))
    
    details = GitlabModuleDetails("import-error-pkg", "gitlab.com", "1", "token")
    with pytest.raises(ImportError):
        install_and_import_from_gitlab(details)
        
    # Test attribute error
    with patch('importlib.util.find_spec', return_value=MagicMock()):
        mock_spec = MagicMock()
        mock_spec.loader = MagicMock()
        mock_spec.loader.exec_module = MagicMock(side_effect=AttributeError("Test AttributeError"))
        
        with patch('importlib.util.find_spec', return_value=mock_spec):
            with pytest.raises(AttributeError):
                details = GitlabModuleDetails("attr-error-pkg", "gitlab.com", "1", "token")
                install_and_import_from_gitlab(details)

def test_call_function_from_gitlab_module(monkeypatch):
    # Test module import failure
    monkeypatch.setattr("modules.sharepoint.presidio_sharepoint.helper.install_and_import_from_gitlab", lambda details: None)
    with pytest.raises(ImportError):
        call_function_from_gitlab_module(b"file", "pdf", "url", "id", "token")
    
    # Test function execution failure
    class MockModule:
        @staticmethod
        def retrieve_texts(*args):
            raise Exception("Simulated retrieve_texts error")
    
    monkeypatch.setattr(
        "modules.sharepoint.presidio_sharepoint.helper.install_and_import_from_gitlab",
        lambda details: MockModule()
    )
    
    with pytest.raises(Exception, match="Simulated retrieve_texts error"):
        call_function_from_gitlab_module(b"file", "pdf", "url", "id", "token")

# Main.py Tests
def test_get_headers_and_token_refresh(service, monkeypatch):
    # Test with existing token
    headers = service.get_headers()
    assert headers["Authorization"] == "Bearer dummy_token"
    
    # Test token refresh when token is None
    service.access_token = None
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"access_token": "new_token_123"}
    mock_response.raise_for_status = lambda: None
    monkeypatch.setattr("requests.post", lambda *args, **kwargs: mock_response)
    
    headers = service.get_headers()
    assert service.access_token == "new_token_123"
    assert headers["Authorization"] == "Bearer new_token_123"

def test_get_access_token(monkeypatch, service):
    # Success case
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"access_token": "access123"}
    mock_resp.raise_for_status = lambda: None
    monkeypatch.setattr("requests.post", lambda url, data: mock_resp)
    
    token = service.get_access_token()
    assert token == "access123"
    
    # Failure case
    def mock_post_failure(*args, **kwargs):
        response = MagicMock()
        response.raise_for_status.side_effect = Exception("Token request failed")
        return response
    
    monkeypatch.setattr("requests.post", mock_post_failure)
    with pytest.raises(Exception):
        service.get_access_token()

def test_get_site_id_from_url(monkeypatch, service):
    # Test cache hit
    url1 = "https://example.sharepoint.com/sites/cached"
    service.site_id_cache[url1] = "cached_site_id"
    
    # Should use cache without making request
    def request_should_not_happen(*args, **kwargs):
        pytest.fail("Request was made when cache should have been used")
    monkeypatch.setattr("requests.get", request_should_not_happen)
    
    site_id = service.get_site_id_from_url(url1)
    assert site_id == "cached_site_id"
    
    # Test teams path
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"id": "teams_site_id"}
    monkeypatch.setattr(service, "get_headers", lambda: {})
    monkeypatch.setattr("requests.get", lambda url, headers: mock_resp)

    url2 = "https://example.sharepoint.com/teams/team-name"
    site_id = service.get_site_id_from_url(url2)
    assert site_id == "teams_site_id"
    assert url2 in service.site_id_cache
    
    # Test sites path
    mock_resp.json.return_value = {"id": "sites_site_id"}
    url3 = "https://example.sharepoint.com/sites/site-name"
    site_id = service.get_site_id_from_url(url3)
    assert site_id == "sites_site_id"
    assert url3 in service.site_id_cache
    
    # Test failure
    mock_resp.status_code = 404
    mock_resp.text = "Not found"
    with pytest.raises(Exception):
        service.get_site_id_from_url("https://example.sharepoint.com/invalid")

def test_get_page_id_from_url(monkeypatch, service):
    # Test with pagination
    def mock_get_with_pagination(url, headers):
        if "$filter=" in url:
            return MagicMock(status_code=200, json=lambda: {
                "value": [],
                "@odata.nextLink": "next-url"
            })
        if "next-url" in url:
            return MagicMock(status_code=200, json=lambda: {
                "value": [{"name": "page.aspx", "id": "page-id"}]
            })
        return MagicMock(status_code=404)

    monkeypatch.setattr("requests.get", mock_get_with_pagination)
    result = service.get_page_id_from_url("site1", "https://example.com/SitePages/page.aspx", "token123")
    assert result == "page-id"
    
    # Test request failure
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal server error"
    monkeypatch.setattr("requests.get", lambda url, headers: mock_resp)
    
    with pytest.raises(Exception, match="Failed to fetch pages"):
        service.get_page_id_from_url("site123", "https://example.com/page.aspx", "token123")
    
    # Test no results
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"value": []}
    monkeypatch.setattr("requests.get", lambda url, headers: mock_resp)
    
    with pytest.raises(Exception, match="Page ID not found"):
        service.get_page_id_from_url("site123", "https://example.com/nonexistent.aspx", "token123")

def test_get_sharepoint_page_with_canvas(monkeypatch, service):
    # Test success case
    mock_resp_success = MagicMock()
    mock_resp_success.status_code = 200
    mock_resp_success.json.return_value = {"page": "data"}
    monkeypatch.setattr("requests.get", lambda url, headers: mock_resp_success)
    
    result = service.get_sharepoint_page_with_canvas("site1", "page1", "token")
    assert result == {"page": "data"}
    
    # Test failure case
    mock_resp_failure = MagicMock()
    mock_resp_failure.status_code = 403
    mock_resp_failure.text = "Access denied"
    monkeypatch.setattr("requests.get", lambda url, headers: mock_resp_failure)
    
    result = service.get_sharepoint_page_with_canvas("site1", "page1", "token")
    assert result is None

def test_extract_sharepoint_links_from_canvas_layout(service):
    # Test horizontal sections
    layout1 = {
        "horizontalSections": [{
            "columns": [{
                "webparts": [{
                    "innerHtml": '<a href="https://example.sharepoint.com/doc">Doc</a>',
                    "data": {
                        "serverProcessedContent": {
                            "links": [{"value": "/sites/site/doc"}]
                        }
                    }
                }]
            }]
        }]
    }
    links1 = service.extract_sharepoint_links_from_canvas_layout(layout1, "https://example.sharepoint.com")
    assert any("sharepoint.com" in l for l in links1)
    
    # Test vertical section
    layout2 = {
        "verticalSection": {
            "columns": [{
                "webparts": [{
                    "innerHtml": '<a href="https://example.sharepoint.com/doc">Vertical Doc</a>',
                    "data": {
                        "serverProcessedContent": {
                            "links": [{"value": "/sites/site/vertical-doc"}]
                        }
                    }
                }]
            }]
        }
    }
    links2 = service.extract_sharepoint_links_from_canvas_layout(layout2, "https://example.sharepoint.com")
    assert any("vertical-doc" in l for l in links2)

def test_extract_all_text_from_page(service):
    # Test with horizontal sections
    json_response1 = {
        "description": "Sample desc",
        "titleArea": {"title": "My Page"},
        "canvasLayout": {
            "horizontalSections": [{
                "columns": [{
                    "webparts": [{
                        "innerHtml": "<p>Hello</p>",
                        "data": {"title": "Block"}
                    }]
                }]
            }]
        }
    }
    text1 = service.extract_all_text_from_page(json_response1)
    assert "Sample desc" in text1
    assert "My Page" in text1
    assert "Hello" in text1
    
    # Test with vertical sections
    json_response2 = {
        "description": "Sample desc",
        "titleArea": {"title": "My Page"},
        "canvasLayout": {
            "verticalSections": [{
                "webparts": [{
                    "innerHtml": "<p>Vertical section content</p>",
                    "data": {"title": "Vertical Block"}
                }]
            }]
        }
    }
    text2 = service.extract_all_text_from_page(json_response2)
    assert "Vertical section content" in text2

def test_get_news_links_from_canvas(monkeypatch, service):
    # Basic test
    canvas_layout = {
        "horizontalSections": [{
            "columns": [{
                "webparts": [{
                    "webPartType": "8c88f208-6c77-4bdb-86a0-0c47b4316588",
                    "data": {
                        "properties": {
                            "filters": [{"value": "TestNews"}]
                        }
                    }
                }]
            }]
        }]
    }
    
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "value": [{"webUrl": "https://example.com/news1", "id": "news1"}]
    }
    
    monkeypatch.setattr("requests.get", lambda *args, **kwargs: mock_resp)
    monkeypatch.setattr(service, "get_headers", lambda: {})
    monkeypatch.setattr(service, "get_sharepoint_page_with_canvas", lambda *args: None)
    
    links = service.get_news_links_from_canvas(canvas_layout, "site1", 1, 2)
    assert len(links) == 1
    assert links[0] == "https://example.com/news1"
    
    # Test with pagination
    first_response = MagicMock()
    first_response.status_code = 200
    first_response.json.return_value = {
        "value": [{"webUrl": "https://example.com/news1", "id": "news1"}],
        "@odata.nextLink": "next-page-url"
    }
    
    second_response = MagicMock()
    second_response.status_code = 200
    second_response.json.return_value = {
        "value": [{"webUrl": "https://example.com/news2", "id": "news2"}]
    }
    
    call_count = [0]
    def mock_pagination(url, headers):
        call_count[0] += 1
        return first_response if call_count[0] == 1 else second_response
    
    monkeypatch.setattr("requests.get", mock_pagination)
    
    links = service.get_news_links_from_canvas(canvas_layout, "site1", 1, 2)
    assert len(links) == 2
    assert "https://example.com/news1" in links
    assert "https://example.com/news2" in links
    
    # Test request failure
    mock_response_failure = MagicMock()
    mock_response_failure.status_code = 403
    mock_response_failure.text = "Access Denied"
    
    monkeypatch.setattr("requests.get", lambda *args, **kwargs: mock_response_failure)
    
    links = service.get_news_links_from_canvas(canvas_layout, "site1", 1, 2)
    assert links == []
    
    # Test invalid sections
    invalid_canvas = {
        "horizontalSections": [None, "string", 123, []]
    }
    
    links = service.get_news_links_from_canvas(invalid_canvas, "site1", 1, 2)
    assert links == []

def test_process_page(monkeypatch, service):
    # Setup test data
    page_url = "https://example.com/page.aspx"
    site_id = "site123"
    response_json = {
        "webUrl": "https://example.com",
        "name": "Test Page",
        "canvasLayout": {}
    }
    
    # Mock dependencies
    monkeypatch.setattr(service, "get_news_links_from_canvas", lambda *args: [])
    monkeypatch.setattr(service, "extract_sharepoint_links_from_canvas_layout", 
                        lambda *args: ["https://example.com/next-page.aspx"])
    monkeypatch.setattr(service, "extract_all_text_from_page", lambda json: "Extracted text")
    
    # Create a mock for get_sharepoint_data
    get_data_mock = MagicMock()
    monkeypatch.setattr(service, "get_sharepoint_data", get_data_mock)
    
    # Test depth equal to max_depth - should not crawl further
    service.process_page(page_url, response_json, site_id, 3, 3)  
    assert get_data_mock.call_count == 0
    
    # Test depth less than max_depth - should crawl linked pages
    service.process_page(page_url, response_json, site_id, 1, 3)
    assert get_data_mock.call_count == 1
    
    # Verify the page was added to document_data
    assert page_url in service.document_data
    assert service.document_data[page_url]["title"] == "Test Page"

def test_get_document_content(monkeypatch, service):
    def mock_get_document_content(self, site_id, document_url):
        return {
            'type': 'document',
            'subtype': 'pdf',
            'title': 'file.pdf',
            'content': 'Mocked content',
            'contentType': 'application/pdf',
            'sourceUrl': document_url
        }
    
    monkeypatch.setattr(service.__class__, "get_document_content", mock_get_document_content)
    
    result = service.get_document_content("site1", "https://example.com/doc.pdf")
    assert result is not None
    assert result["type"] == "document"
    assert result["content"] == "Mocked content"
    
    # Test no match case with actual implementation
    monkeypatch.undo()
    monkeypatch.setattr(service, "get_headers", lambda: {})
    monkeypatch.setattr("requests.get", lambda *a, **k: MagicMock(
        status_code=200,
        json=lambda: {"value": [{"id": "list123"}]} if "lists" in a[0] else {"value": []}
    ))

    result = service.get_document_content("site1", "https://example.com/Documents/missing.pdf")
    assert result is None

def test_get_sharepoint_data(monkeypatch, service):
    # Reset service state
    service.visited_urls.clear()
    service.document_data.clear()
    
    # Test max depth and already visited checks
    result = service.get_sharepoint_data("https://example.com", max_depth=3, current_depth=4)
    assert result is None
    
    service.visited_urls.add("https://example.com/visited")
    result = service.get_sharepoint_data("https://example.com/visited", max_depth=3, current_depth=1)
    assert result is None
    
    # Test document URL handling
    service.document_data.clear()
    start_url = "https://example.com/Documents/file.pdf"
    
    monkeypatch.setattr(service, "get_site_id_from_url", lambda url: "site1")
    monkeypatch.setattr("modules.sharepoint.presidio_sharepoint.main.is_document_url", lambda url: True)
    
    doc_data = {
        'type': 'document',
        'subtype': 'pdf',
        'title': 'file.pdf',
        'content': 'Document content',
        'sourceUrl': start_url
    }
    monkeypatch.setattr(service, "get_document_content", lambda *args: doc_data)
    
    result = service.get_sharepoint_data(start_url, max_depth=2)
    
    assert len(result) == 1
    assert result[0]['title'] == 'file.pdf'
    assert result[0]['content'] == 'Document content'
    
    # Test page URL handling
    service.document_data.clear()
    page_url = "https://example.com/sites/test/SitePages/page.aspx"
    
    monkeypatch.setattr("modules.sharepoint.presidio_sharepoint.main.is_document_url", lambda url: False)
    monkeypatch.setattr(service, "get_access_token", lambda: "access_token")
    monkeypatch.setattr(service, "get_page_id_from_url", lambda *args: "page1")
    
    response_json = {
        "webUrl": "https://example.com/sites/test",
        "name": "Test Page",
        "canvasLayout": {}
    }
    monkeypatch.setattr(service, "get_sharepoint_page_with_canvas", lambda *args: response_json)
    monkeypatch.setattr(service, "process_page", lambda *args: None)
    
    service.document_data[page_url] = {
        'type': 'page',
        'title': 'Test Page',
        'content': 'Test content',
        'sourceUrl': page_url
    }
    
    result = service.get_sharepoint_data(page_url, max_depth=2)
    
    assert len(result) == 1
    assert result[0]['title'] == 'Test Page'
    assert result[0]['content'] == 'Test content'
    
    # Test exception handling
    service.document_data.clear()
    
    def mock_get_site_id_with_exception(*args):
        raise Exception("Simulated error")
    
    monkeypatch.setattr(service, "get_site_id_from_url", mock_get_site_id_with_exception)
    
    result = service.get_sharepoint_data(page_url, max_depth=2)
    assert result is None

def test_process_page_full_coverage(monkeypatch, service):
    """Test the process_page method for full coverage."""
    # Test data
    page_url = "https://example.com/sites/test/SitePages/page.aspx"
    site_id = "site123"
    response_json = {
        "webUrl": "https://example.com/sites/test",
        "name": "Page Title",
        "canvasLayout": {}
    }
    
    # Mock extract_all_text_from_page
    monkeypatch.setattr(
        service, "extract_all_text_from_page", 
        lambda json: "Page content text"
    )
    
    # 1. Mock get_news_links_from_canvas
    monkeypatch.setattr(
        service, "get_news_links_from_canvas",
        lambda canvas, site_id, current_depth, max_depth: []
    )
    
    # 2. Mock extract_sharepoint_links_from_canvas_layout
    monkeypatch.setattr(
        service, "extract_sharepoint_links_from_canvas_layout",
        lambda canvas, base_url: [
            "https://example.com/sites/test/SitePages/page2.aspx"
        ]
    )
    
    # 3. Mock get_sharepoint_data to track calls (specifically for line 365-366)
    get_data_calls = []
    def mock_get_data(url, max_depth=3, current_depth=0):
        get_data_calls.append((url, max_depth, current_depth))
        return None
    
    monkeypatch.setattr(service, "get_sharepoint_data", mock_get_data)
    
    # 4. Call process_page
    service.process_page(page_url, response_json, site_id, 1, 3)
    
    # 5. Assertions
    assert page_url in service.document_data
    assert service.document_data[page_url]["type"] == "page"
    assert service.document_data[page_url]["title"] == "Page Title"
    assert service.document_data[page_url]["content"] == "Page content text"
    
    # Verify that get_sharepoint_data was called for the link
    assert len(get_data_calls) == 1
    assert get_data_calls[0][0] == "https://example.com/sites/test/SitePages/page2.aspx"
    assert get_data_calls[0][2] == 2  # current_depth + 1