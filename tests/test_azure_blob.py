import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from azure.core.exceptions import ResourceNotFoundError, ServiceRequestError, AzureError
from modules.azure_blob.presidio_azure_blob.main import _connect, _list_blobs, _download_blob, retrieve_files

def test_connect_success():
    with patch('azure.storage.blob.BlobServiceClient.from_connection_string') as mock_blob_service, \
         patch('os.getenv', return_value='test_connection_string'):
        mock_container_client = MagicMock()
        mock_blob_service.return_value.get_container_client.return_value = mock_container_client

        config = {'container_name': 'test-container'}
        client = _connect(config)
        assert client is not None



def test_connect_resource_not_found():
    with patch('azure.storage.blob.BlobServiceClient.from_connection_string') as mock_blob_service, \
         patch('os.getenv', return_value='test_connection_string'):
        mock_blob_service.return_value.get_container_client.side_effect = ResourceNotFoundError("Container not found")
        
        with pytest.raises(HTTPException) as excinfo:
            _connect({'container_name': 'non-existent-container'})
        assert excinfo.value.status_code == 404
        assert "Container 'non-existent-container' not found" in str(excinfo.value.detail)

def test_connect_service_request_error():
    with patch('azure.storage.blob.BlobServiceClient.from_connection_string') as mock_blob_service, \
         patch('os.getenv', return_value='test_connection_string'):
        mock_blob_service.side_effect = ServiceRequestError("Connection error")
        
        with pytest.raises(HTTPException) as excinfo:
            _connect({'container_name': 'test-container'})
        assert excinfo.value.status_code == 500
        assert "Error connecting to Azure Blob Storage" in str(excinfo.value.detail)

def test_connect_azure_error():
    with patch('azure.storage.blob.BlobServiceClient.from_connection_string') as mock_blob_service, \
         patch('os.getenv', return_value='test_connection_string'):
        mock_blob_service.side_effect = AzureError("Azure error")
        
        with pytest.raises(HTTPException) as excinfo:
            _connect({'container_name': 'test-container'})
        assert excinfo.value.status_code == 500
        assert "Azure Blob Storage error" in str(excinfo.value.detail)

def test_list_blobs_success():
    mock_container_client = MagicMock()
    # Create mock blobs with proper name attribute
    mock_blob1 = MagicMock()
    mock_blob1.name = 'test.pdf'
    mock_blob2 = MagicMock()
    mock_blob2.name = 'test.docx'
    
    # Set up the list_blobs method to return these mock objects
    mock_container_client.list_blobs.return_value = [mock_blob1, mock_blob2]

    blobs = _list_blobs(mock_container_client)
    assert len(blobs) == 2
    assert blobs[0].name == 'test.pdf'


def test_list_blobs_with_prefix_and_extensions():
    mock_container_client = MagicMock()
    mock_blob1 = MagicMock()
    mock_blob1.name = 'folder/test.pdf'
    mock_blob2 = MagicMock()
    mock_blob2.name = 'folder/test.txt'
    mock_container_client.list_blobs.return_value = [mock_blob1, mock_blob2]

    # Pass both prefix and extensions parameters
    blobs = _list_blobs(mock_container_client, prefix='folder/', extensions=['pdf', 'txt'])
    assert len(blobs) == 2


def test_list_blobs_resource_not_found():
    mock_container_client = MagicMock()
    mock_container_client.list_blobs.side_effect = ResourceNotFoundError("Container not found")

    with pytest.raises(HTTPException) as excinfo:
        _list_blobs(mock_container_client)
    assert excinfo.value.status_code == 404
    assert "Container not found" in str(excinfo.value.detail)

def test_list_blobs_azure_error():
    mock_container_client = MagicMock()
    mock_container_client.list_blobs.side_effect = AzureError("Azure error")

    with pytest.raises(HTTPException) as excinfo:
        _list_blobs(mock_container_client)
    assert excinfo.value.status_code == 500
    assert "Azure Blob Storage error" in str(excinfo.value.detail)

def test_download_blob_success():
    mock_container_client = MagicMock()
    mock_blob_client = MagicMock()
    mock_blob_client.download_blob.return_value.readall.return_value = b'test content'
    mock_container_client.get_blob_client.return_value = mock_blob_client

    file_name, content = _download_blob(mock_container_client, 'test.pdf')
    assert file_name == 'test.pdf'
    assert content == b'test content'

def test_download_blob_resource_not_found():
    mock_container_client = MagicMock()
    mock_container_client.get_blob_client.return_value.download_blob.side_effect = ResourceNotFoundError("Blob not found")

    with pytest.raises(HTTPException) as excinfo:
        _download_blob(mock_container_client, 'non-existent.pdf')
    assert excinfo.value.status_code == 404
    assert "Blob 'non-existent.pdf' not found" in str(excinfo.value.detail)

def test_download_blob_azure_error():
    mock_container_client = MagicMock()
    mock_container_client.get_blob_client.return_value.download_blob.side_effect = AzureError("Azure error")

    with pytest.raises(HTTPException) as excinfo:
        _download_blob(mock_container_client, 'test.pdf')
    assert excinfo.value.status_code == 500
    assert "Azure Blob Storage error" in str(excinfo.value.detail)

def test_retrieve_files_success():
    with patch('modules.azure_blob.presidio_azure_blob.main._connect') as mock_connect, \
         patch('modules.azure_blob.presidio_azure_blob.main._list_blobs') as mock_list_blobs, \
         patch('modules.azure_blob.presidio_azure_blob.main._download_blob') as mock_download_blob:
        
        mock_container_client = MagicMock()
        mock_connect.return_value = mock_container_client
        
        mock_blob1 = MagicMock(name='test1.pdf')
        mock_blob2 = MagicMock(name='test2.docx')
        mock_list_blobs.return_value = [mock_blob1, mock_blob2]
        
        mock_download_blob.side_effect = [
            ('test1.pdf', b'content1'),
            ('test2.docx', b'content2')
        ]

        config = {'container_name': 'test-container'}
        files = retrieve_files(config)
        assert len(files) == 2
        assert files[0].filename == 'test1.pdf'
        assert files[1].filename == 'test2.docx'

def test_retrieve_files_http_exception():
    with patch('modules.azure_blob.presidio_azure_blob.main._connect') as mock_connect:
        mock_connect.side_effect = HTTPException(status_code=400, detail="Test error")
        
        with pytest.raises(HTTPException) as excinfo:
            retrieve_files({'container_name': 'test-container'})
        assert excinfo.value.status_code == 400
        assert "Test error" in str(excinfo.value.detail)

def test_retrieve_files_unexpected_error():
    with patch('modules.azure_blob.presidio_azure_blob.main._connect') as mock_connect:
        mock_connect.side_effect = Exception("Unexpected error")
        
        with pytest.raises(HTTPException) as excinfo:
            retrieve_files({'container_name': 'test-container'})
        assert excinfo.value.status_code == 500
        assert "Unexpected error retrieving files" in str(excinfo.value.detail)
