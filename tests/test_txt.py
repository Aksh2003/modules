import pytest
from modules.txt.presidio_txt.main import retrieve_texts

# Test case for valid UTF-8 text
def test_valid_utf8_text():
    input_bytes = b"Hello, world!"
    expected = ["Hello, world!"]
    assert retrieve_texts(input_bytes) == expected

# Test case for multiline text
def test_multiline_text():
    input_bytes = b"Line one\nLine two\nLine three"
    expected = ["Line one\nLine two\nLine three"]
    assert retrieve_texts(input_bytes) == expected

# Test case for empty bytes
def test_empty_bytes():
    input_bytes = b""
    expected = [""]
    assert retrieve_texts(input_bytes) == expected

# Test case for UTF-8 text with special characters
def test_utf8_special_characters():
    input_bytes = "Café résumé naïve jalapeño".encode("utf-8")
    expected = ["Café résumé naïve jalapeño"]
    assert retrieve_texts(input_bytes) == expected

# Test case for invalid UTF-8 bytes
def test_invalid_utf8_bytes():
    input_bytes = b'\xff\xfe\xfd'
    with pytest.raises(UnicodeDecodeError):  
        retrieve_texts(input_bytes)