import pytest
from modules.log.presidio_log import retrieve_texts

def test_basic_text_retrieval():
    """Test basic text retrieval functionality"""
    sample_text = "Hello, World!".encode('utf-8')
    result = retrieve_texts(sample_text)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0] == "Hello, World!"

def test_empty_input():
    """Test handling of empty input"""
    empty_bytes = b""
    result = retrieve_texts(empty_bytes)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0] == ""

def test_special_characters():
    """Test handling of special characters"""
    special_text = "Hello 世界! ñ € ♥".encode('utf-8')
    result = retrieve_texts(special_text)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0] == "Hello 世界! ñ € ♥"

def test_multiline_text():
    """Test handling of multi-line text"""
    multiline_text = """Line 1
    Line 2
    Line 3""".encode('utf-8')
    result = retrieve_texts(multiline_text)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0].count('\n') == 2
    assert "Line 1" in result[0]
    assert "Line 2" in result[0]
    assert "Line 3" in result[0]

def test_invalid_utf8():
    """Test handling of invalid UTF-8 bytes"""
    invalid_bytes = b'\xff\xfe\xfd'  # Invalid UTF-8 sequence
    with pytest.raises(UnicodeDecodeError):
        retrieve_texts(invalid_bytes)
