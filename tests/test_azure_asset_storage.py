import pytest
from unittest.mock import MagicMock, patch
from modules.azure_asset_storage.presidio_azure_asset_storage.main import AzureAssetStorage 


@pytest.fixture
def mock_config():
    return {
        "files_container": "test-container",
        "azure_blob_connection_string": "DefaultEndpointsProtocol=https;AccountName=mock;AccountKey=fakekey;EndpointSuffix=core.windows.net"
    }


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_init_success(mock_blob_service_client, mock_config):
    instance = AzureAssetStorage(mock_config)
    mock_blob_service_client.from_connection_string.assert_called_once_with(mock_config["azure_blob_connection_string"])
    assert instance.container_name == "test-container"


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_init_failure(mock_blob_service_client):
    mock_blob_service_client.from_connection_string.side_effect = Exception("Boom!")
    with pytest.raises(Exception, match="Error initializing Azure Blob: Boom!"):
        AzureAssetStorage({
            "files_container": "fail-container",
            "azure_blob_connection_string": "invalid"
        })


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_upload_logo_success(mock_blob_service_client, mock_config):
    mock_container = MagicMock()
    mock_blob_service_client.from_connection_string.return_value.get_container_client.return_value = mock_container

    storage = AzureAssetStorage(mock_config)
    result = storage.upload_logo("client1", b"light", b"dark")

    assert result == ("test-container#clients/client1/logos/light_logo.png",
                      "test-container#clients/client1/logos/dark_logo.png")
    assert mock_container.upload_blob.call_count == 2


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_upload_logo_failure(mock_blob_service_client, mock_config):
    mock_container = MagicMock()
    mock_container.upload_blob.side_effect = Exception("Upload error")
    mock_blob_service_client.from_connection_string.return_value.get_container_client.return_value = mock_container

    storage = AzureAssetStorage(mock_config)
    with pytest.raises(Exception, match="Error uploading logos to Azure Blob: Upload error"):
        storage.upload_logo("client2", b"light", b"dark")


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.generate_blob_sas")
@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_generate_access_url_success(mock_blob_service_client, mock_generate_sas, mock_config):
    mock_generate_sas.return_value = "sastoken"
    mock_blob_client = MagicMock()
    mock_blob_client.url = "https://blob.url/myblob"
    mock_blob_service_client.from_connection_string.return_value.get_blob_client.return_value = mock_blob_client

    storage = AzureAssetStorage(mock_config)
    result = storage.generate_access_url("test-container#path/to/blob.txt")
    assert result == "https://blob.url/myblob?sastoken"


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_generate_access_url_failure(mock_blob_service_client, mock_config):
    mock_blob_service_client.from_connection_string.return_value.get_blob_client.side_effect = Exception("Boom!")

    storage = AzureAssetStorage(mock_config)
    with pytest.raises(Exception, match="Error generating SAS URL: Boom!"):
        storage.generate_access_url("test-container#broken/path")


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_upload_files_success(mock_blob_service_client, mock_config):
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_blob.url = "https://blob.core.windows.net/file.pdf"

    mock_container.get_blob_client.return_value = mock_blob
    mock_blob_service_client.from_connection_string.return_value.get_container_client.return_value = mock_container

    storage = AzureAssetStorage(mock_config)
    url = storage.upload_files("clientx", "file.pdf", b"filecontent", "application/pdf")

    assert url == "https://blob.core.windows.net/file.pdf"
    mock_blob.upload_blob.assert_called_once()


@patch("modules.azure_asset_storage.presidio_azure_asset_storage.main.BlobServiceClient")
def test_upload_files_failure(mock_blob_service_client, mock_config):
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_blob.upload_blob.side_effect = Exception("Failed to upload")
    mock_container.get_blob_client.return_value = mock_blob
    mock_blob_service_client.from_connection_string.return_value.get_container_client.return_value = mock_container

    storage = AzureAssetStorage(mock_config)
    with pytest.raises(Exception, match="Error uploading file to Azure Blob: Failed to upload"):
        storage.upload_files("clientx", "file.txt", b"data", "text/plain")
