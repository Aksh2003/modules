import pytest
import warnings
from unittest.mock import Mock, patch, MagicMock
from io import BytesIO
import PyPDF2
from modules.pdf.presidio_pdf import retrieve_texts

# Suppress PyPDF2 deprecation warning
@pytest.fixture(autouse=True)
def ignore_pypdf2_warning():
    warnings.filterwarnings("ignore", category=DeprecationWarning, module="PyPDF2")
    yield

@pytest.fixture
def mock_pdf_content():
    return b"mock pdf content"

@pytest.fixture
def mock_pypdf2_success():
    mock_page = Mock()
    mock_page.extract_text.return_value = "Test content page"
    
    mock_reader = Mock()
    mock_reader.pages = [mock_page, mock_page]  # Simulate 2 pages
    
    with patch('PyPDF2.PdfReader', return_value=mock_reader):
        yield

@pytest.fixture
def mock_pikepdf_success():
    mock_page = Mock()
    mock_page.get_text.return_value = "Test content page"
    
    mock_pdf = MagicMock()
    mock_pdf.pages = [mock_page, mock_page]  # Simulate 2 pages
    mock_pdf.__enter__.return_value = mock_pdf
    
    with patch('pikepdf.open', return_value=mock_pdf):
        yield

def test_retrieve_texts_pypdf2_success(mock_pdf_content, mock_pypdf2_success):
    """Test successful text extraction using PyPDF2"""
    result = retrieve_texts(mock_pdf_content)
    assert isinstance(result, list)
    assert len(result) == 1
    assert "Test content page" in result[0]
    assert result[0].count("Test content page") == 2  # Two pages of content

def test_retrieve_texts_pikepdf_fallback(mock_pdf_content, mock_pikepdf_success):
    """Test fallback to pikepdf when PyPDF2 fails"""
    with patch('PyPDF2.PdfReader', side_effect=PyPDF2.errors.PdfReadError):
        result = retrieve_texts(mock_pdf_content)
        assert isinstance(result, list)
        assert len(result) == 1
        assert "Test content page" in result[0]
        assert result[0].count("Test content page") == 2  # Two pages of content

def test_retrieve_texts_empty_pdf():
    """Test handling of PDF with no content"""
    mock_empty_reader = Mock()
    mock_empty_reader.pages = []
    
    with patch('PyPDF2.PdfReader', return_value=mock_empty_reader):
        result = retrieve_texts(b"empty pdf")
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] == ""

def test_retrieve_texts_single_page():
    """Test handling of single page PDF"""
    mock_page = Mock()
    mock_page.extract_text.return_value = "Single page content"
    
    mock_reader = Mock()
    mock_reader.pages = [mock_page]
    
    with patch('PyPDF2.PdfReader', return_value=mock_reader):
        result = retrieve_texts(b"single page pdf")
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] == "Single page content"

def test_retrieve_texts_special_characters():
    """Test handling of special characters in PDF"""
    mock_page = Mock()
    mock_page.extract_text.return_value = "Special チャラクターズ 测试 🌟"
    
    mock_reader = Mock()
    mock_reader.pages = [mock_page]
    
    with patch('PyPDF2.PdfReader', return_value=mock_reader):
        result = retrieve_texts(b"special chars pdf")
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] == "Special チャラクターズ 测试 🌟"

def test_retrieve_texts_both_readers_fail(mock_pdf_content):
    """Test handling when both PDF readers fail"""
    with patch('PyPDF2.PdfReader', side_effect=PyPDF2.errors.PdfReadError), \
         patch('pikepdf.open', side_effect=Exception("Pikepdf failed")):
        with pytest.raises(Exception):
            retrieve_texts(mock_pdf_content)

def test_retrieve_texts_invalid_bytes():
    """Test handling of invalid bytes input"""
    with pytest.raises(Exception):
        retrieve_texts(b"not a pdf")
