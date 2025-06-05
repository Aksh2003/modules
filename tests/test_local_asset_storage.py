import pytest
from modules.local_asset_storage.presidio_local_asset_storage.main import LocalAssetStorage 


@pytest.fixture
def mock_config():
    return {
        "base_path": "test",
    }

def test_init_success(mock_config):
    instance = LocalAssetStorage(mock_config)
    assert instance.base_path.as_posix() == "test"

# TODO: Mock file.open and file.write and Path.mkdir
# CAUTION: Running this test will create test folder and files inside it
def test_upload_logo_success(mock_config):
    storage = LocalAssetStorage(mock_config)
    result = storage.upload_logo("client1", b"light", b"dark")

    assert result == ("test/clients/client1/logos/light_logo.png",
                      "test/clients/client1/logos/dark_logo.png")
    
def test_generate_access_url_success(mock_config):
    storage = LocalAssetStorage(mock_config)
    result = storage.generate_access_url("test/anything.txt")
    assert result == "test/anything.txt"

# TODO: Mock file.open and file.write and Path.mkdir
# CAUTION: Running this test will create test folder and files inside it
def test_upload_files_success(mock_config):
    storage = LocalAssetStorage(mock_config)
    url = storage.upload_files("file.pdf", b"filecontent", "application/pdf")

    assert url == "test/file.pdf"