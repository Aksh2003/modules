import pytest
import openpyxl
from io import BytesIO
from modules.xlsx.presidio_xlsx import retrieve_texts  

def test_retrieve_texts_from_xlsx():
    # Create a test workbook in memory
    wb = openpyxl.Workbook()
    sheet = wb.active
    sheet.title = "TestSheet"
    sheet.append(["Name", "Age", None])   
    sheet.append(["Alice", 30, "Data"])   

    # Save to bytes
    file_stream = BytesIO()
    wb.save(file_stream)
    file_bytes = file_stream.getvalue()

    # Run the function
    result = retrieve_texts(file_bytes)

    # Assertions
    assert isinstance(result, list)
    assert len(result) == 1  
    assert "Name" in result[0]
    assert "Alice" in result[0]
    assert "30" in result[0]
    assert "Data" in result[0]
    assert "None" not in result[0]  
