import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from modules.public_url.presidio_public_url import PresidioUrl
from bs4 import BeautifulSoup 

# ---------- TEST: URL Validation ----------

# Test to check if a valid URL is correctly identified
def test_valid_url():
    p = PresidioUrl(config={})
    assert p.check_parsed_url("https://example.com")

# Test to check if a URL without a scheme is correctly identified as invalid
def test_invalid_url_no_scheme():
    p = PresidioUrl(config={})
    assert not p.check_parsed_url("example.com")

# Test to check if an empty URL is correctly identified as invalid
def test_invalid_url_empty():
    p = PresidioUrl(config={})
    assert not p.check_parsed_url("")

# Test to check if a valid HTTPS URL is correctly identified
def test_valid_https_url():
    p = PresidioUrl(config={})
    assert p.check_parsed_url("https://www.google.com")

# Test to check if a malformed URL is correctly identified as invalid
def test_invalid_url_format():
    p = PresidioUrl(config={})
    assert not p.check_parsed_url("htp:/broken")

# ---------- TEST: Page Content ----------

# Test to check if page content is successfully retrieved for a valid URL
@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_success(mock_get):
    html = "<html><body><p>Hello World</p><a href='file.txt'>file</a></body></html>"

    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = html
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    p._download_file = AsyncMock(return_value=MagicMock(getvalue=lambda: b"mocked content"))

    result = await p.get_single_url_data("https://example.com")
    assert result is not None
    assert "Hello World" in result["text"]
    assert len(result["files"]) == 1
    assert result["files"][0]["file"] == b"mocked content"

# Test to check if a 404 error is correctly handled when retrieving page content
@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_404(mock_get):
    mock_response = AsyncMock()
    mock_response.status = 404
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    result = await p.get_single_url_data("https://example.com/404")
    assert result is None

# Test to check if an invalid URL is correctly handled when retrieving page content
@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_invalid_url(mock_get):
    p = PresidioUrl(config={})
    result = await p.get_single_url_data("invalid-url")
    assert result is None

# Test to check if multiple attachments are correctly retrieved from page content
@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_with_multiple_attachments(mock_get):
    html = """
        <html><body>
        <a href="file1.txt">File 1</a>
        <a href="file2.csv">File 2</a>
        <a href="image.jpg">Should Skip</a>
        </body></html>
    """
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = html
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    p._download_file = AsyncMock(return_value=MagicMock(getvalue=lambda: b"mocked file"))

    result = await p.get_single_url_data("https://example.com")
    assert result is not None
    assert len(result["files"]) == 2
    assert result["files"][0]["extension"] in ("txt", "csv")

# Test to check if file download failures are correctly handled when retrieving page content
@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_file_download_fails(mock_get):
    html = "<html><body><a href='file.txt'>File</a></body></html>"
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = html
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    p._download_file = AsyncMock(return_value=None)

    result = await p.get_single_url_data("https://example.com")
    assert result is not None
    assert result["files"] == []

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_invalid_url_check(mock_get):
    p = PresidioUrl(config={})
    result = await p.get_page_content("not-a-valid-url", session=AsyncMock())
    assert result is None

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_http_error(mock_get):
    mock_response = AsyncMock()
    mock_response.status = 500
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    result = await p.get_single_url_data("https://example.com")
    assert result is None

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get", side_effect=Exception("Boom"))
async def test_get_page_content_raises_exception(mock_get):
    p = PresidioUrl(config={})
    result = await p.get_single_url_data("https://example.com")
    assert result is None

@pytest.mark.asyncio
async def test_download_file_invalid_url():
    p = PresidioUrl(config={})
    session = AsyncMock()
    result = await p._download_file("bad-url", session)
    assert result is None

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.PresidioUrl.get_page_content")
async def test_get_pages_from_urls_success(mock_get_page_content):
    mock_get_page_content.side_effect = [
        {"text": "Page 1", "files": []},
        {"text": "Page 2", "files": []}
    ]

    p = PresidioUrl(config={})
    results = await p.get_pages_from_urls(["https://a.com", "https://b.com"])
    assert len(results) == 2
    assert results[0]["text"] == "Page 1"
    assert results[1]["text"] == "Page 2"

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.PresidioUrl.get_page_content")
async def test_get_pages_from_urls_with_exception(mock_get_page_content):
    mock_get_page_content.side_effect = [
        {"text": "Page 1", "files": []},
        Exception("Boom!")
    ]

    p = PresidioUrl(config={})
    results = await p.get_pages_from_urls(["https://a.com", "https://b.com"])
    assert len(results) == 1
    assert results[0]["text"] == "Page 1"

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_get_page_content_strips_script_style(mock_get):
    html = "<html><head><style>body {}</style><script>console.log()</script></head><body><p>Clean text</p></body></html>"

    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = html
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    p._download_file = AsyncMock(return_value=None)  # skip files

    result = await p.get_single_url_data("https://example.com")
    assert result is not None
    assert "Clean text" in result["text"]
    assert "console" not in result["text"]
    assert "body" not in result["text"]

@pytest.mark.asyncio
async def test_extract_file_links_skips_non_files():
    html = "<html><body><a href='/noext'>Skip Me</a></body></html>"
    soup = BeautifulSoup(html, "html.parser")
    p = PresidioUrl(config={})
    result = await p._extract_file_links(soup, "https://example.com")
    assert result == []

def test_check_parsed_url_valid():
    p = PresidioUrl(config={})
    assert p.check_parsed_url("https://example.com") is True

def test_check_parsed_url_invalid():
    p = PresidioUrl(config={})
    assert p.check_parsed_url("example.com") is False

def test_check_parsed_url_empty():
    p = PresidioUrl(config={})
    assert p.check_parsed_url("") is False

def test_check_parsed_url_raises_valueerror():
    p = PresidioUrl(config={})
    
    with patch("modules.public_url.presidio_public_url.main.urlparse", side_effect=ValueError("Boom")):
        result = p.check_parsed_url("https://example.com")
        assert result is False

@pytest.mark.asyncio
async def test_download_file_invalid_url():
    p = PresidioUrl(config={})
    session = AsyncMock()
    result = await p._download_file("not-a-valid-url", session)
    assert result is None

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_download_file_success(mock_get):
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.read.return_value = b"hello world"
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    session = AsyncMock()
    session.get = mock_get

    result = await p._download_file("https://example.com/file.txt", session)
    assert result.read() == b"hello world"

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_download_file_http_error(mock_get):
    mock_response = AsyncMock()
    mock_response.status = 404
    mock_get.return_value.__aenter__.return_value = mock_response

    p = PresidioUrl(config={})
    session = AsyncMock()
    session.get = mock_get

    result = await p._download_file("https://example.com/file.txt", session)
    assert result is None

@pytest.mark.asyncio
@patch("modules.public_url.presidio_public_url.main.aiohttp.ClientSession.get")
async def test_download_file_exception(mock_get):
    mock_get.side_effect = Exception("Network error")

    p = PresidioUrl(config={})
    session = AsyncMock()
    session.get = mock_get

    result = await p._download_file("https://example.com/file.txt", session)
    assert result is None
