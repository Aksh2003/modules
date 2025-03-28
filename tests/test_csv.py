import pytest
from modules.csv.presidio_csv.main import retrieve_texts

def test_valid_utf8_bytes():
    file = b"Hello, world!"
    expected = ["Hello, world!"]
    assert retrieve_texts(file) == expected

def test_empty_bytes():
    file = b""
    expected = [""]
    assert retrieve_texts(file) == expected

def test_invalid_utf8_bytes():
    file = b"\x80\x81\x82"
    with pytest.raises(UnicodeDecodeError):
        retrieve_texts(file)
