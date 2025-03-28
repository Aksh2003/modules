import pytest
from modules.docx.presidio_docx import retrieve_texts
from docx import Document
from io import BytesIO

def test_valid_docx_file():
    # Create a simple DOCX file in memory
    doc = Document()
    doc.add_paragraph("Hello, world!")
    doc.add_paragraph("This is a test.")
    file = BytesIO()
    doc.save(file)
    file.seek(0)

    expected = ["Hello, world!This is a test."]
    assert retrieve_texts(file.read()) == expected

def test_empty_docx_file():
    doc = Document()
    file = BytesIO()
    doc.save(file)
    file.seek(0)

    expected = [""]
    assert retrieve_texts(file.read()) == expected

def test_invalid_docx_file():
    file = b"Not a DOCX file"
    with pytest.raises(Exception):
        retrieve_texts(file)
