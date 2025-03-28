import pytest
from unittest.mock import MagicMock, patch
from modules.azure_vectorizer.presidio_azure_vectorizer.main import AzureVectorizer
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.core.credentials import AzureKeyCredential

@pytest.fixture
def config():
    return {
        "ai_search_endpoint": "https://test.search.windows.net",
        "ai_search_key": "test_key",
        "index_name": "test_index",
        "openai_endpoint": "https://api.openai.com",
        "openai_key": "openai_key",
        "model_deployment_name": "deployment_name",
        "model_name": "model_name"
    }

@pytest.fixture
def azure_vectorizer(config):
    with patch.object(SearchIndexClient, '__init__', lambda x, endpoint, credential: None):
        with patch.object(SearchClient, '__init__', lambda x, endpoint, index_name, credential: None):
            azure_vectorizer = AzureVectorizer(config)
            azure_vectorizer.search_client = MagicMock()
            azure_vectorizer.search_client._index_name = config["index_name"]
            return azure_vectorizer

def test_initialization(azure_vectorizer, config):
    assert azure_vectorizer.config == config
    assert isinstance(azure_vectorizer.search_index_client, SearchIndexClient)
    assert isinstance(azure_vectorizer.search_client, MagicMock) 

def test_map_field_type(azure_vectorizer):
    # Test all field types
    field_types = [
        "String", "Int32", "Int64", "Double", "Boolean", "DateTimeOffset",
        "GeographyPoint", "CollectionString", "CollectionInt32", "CollectionDouble",
        "CollectionBoolean", "CollectionDateTimeOffset", "VectorEmbedding"
    ]
    for field_type in field_types:
        assert azure_vectorizer._map_field_type(field_type) is not None
    assert azure_vectorizer._map_field_type("String") is not None
    assert azure_vectorizer._map_field_type("Int32") is not None
    assert azure_vectorizer._map_field_type("NonExistentType") is None

def test_create_or_update_index(azure_vectorizer):
    # Mock the _index_name attribute
    azure_vectorizer.search_client._index_name = "test_index"
    # Test with metadata fields
    with patch.object(azure_vectorizer.search_index_client, 'create_or_update_index', return_value=None) as mock_method:
        metadata_fields = [
            {"name": "dummy", "type": "String"},
            {"name": "complexField", "type": "ComplexType", "fields": [{"name": "subField", "type": "Int32"}]}
        ]
        azure_vectorizer.create_or_update_index(metadata_fields=metadata_fields)
        mock_method.assert_called_once()
        with patch.object(azure_vectorizer.search_index_client, 'create_or_update_index', return_value=None) as mock_method:
            with patch.object(azure_vectorizer, 'config', {
                'index_name': 'dummy_index',
                'openai_endpoint': 'dummy_endpoint',
                'openai_key': 'dummy_key',
                'model_deployment_name': 'dummy_deployment',
                'model_name': 'dummy_model'
            }):
                azure_vectorizer.create_or_update_index(metadata_fields=[{"name": "dummy", "type": "String"}])
            mock_method.assert_called_once()

def test_store_documents(azure_vectorizer):
    # Mock the _index_name attribute
    azure_vectorizer.search_client._index_name = "test_index"
    # Test with valid documents
    with patch.object(azure_vectorizer.search_client, 'upload_documents', return_value=None) as mock_method:
        documents = [{"id": "dummy_id", "content": "dummy content", "chunk_vector": [0.0, 0.0, 0.0]}]
        azure_vectorizer.store_documents(documents)
        mock_method.assert_called_once_with(documents)

    # Test with empty documents
    with patch.object(azure_vectorizer.search_client, 'upload_documents', return_value=None) as mock_method:
        documents = []
        azure_vectorizer.store_documents(documents)
        mock_method.assert_called_once_with(documents)
        with patch.object(azure_vectorizer.search_client, 'upload_documents', return_value=None) as mock_method:
            documents = [{"id": "dummy_id", "content": "dummy content", "chunk_vector": [0.0, 0.0, 0.0]}]
            with patch.object(azure_vectorizer, 'config', {
                'index_name': 'dummy_index',
                'openai_endpoint': 'dummy_endpoint',
                'openai_key': 'dummy_key',
                'model_deployment_name': 'dummy_deployment',
                'model_name': 'dummy_model'
            }):
                azure_vectorizer.store_documents(documents)
            mock_method.assert_called_once_with(documents)
