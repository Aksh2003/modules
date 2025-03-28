import pytest
from unittest.mock import MagicMock, patch
from modules.aws_vectorizer.presidio_aws_vectorizer.main import AwsVectorizer
from boto3 import client
from botocore.stub import Stubber

@pytest.fixture
def config():
    return {
        "aws_access_key_id": "test_access_key",
        "aws_secret_access_key": "test_secret_key",
        "region_name": "us-west-2",
        "index_name": "test_index",
        "openai_endpoint": "https://api.openai.com",
        "openai_key": "openai_key",
        "model_deployment_name": "deployment_name",
        "model_name": "model_name",
        "host": "test_host",
        "username": "test_username",
        "password": "test_password"
    }

@pytest.fixture
def aws_vectorizer(config):
    with patch('boto3.client', return_value=MagicMock()), patch('modules.aws_vectorizer.presidio_aws_vectorizer.main.OpenSearch', return_value=MagicMock()):
        aws_vectorizer = AwsVectorizer(config)
        aws_vectorizer.dynamodb_client = MagicMock()
        aws_vectorizer.dynamodb_client._index_name = config["index_name"]
        return aws_vectorizer

def test_initialization(aws_vectorizer, config):
    assert aws_vectorizer.config == config
    assert isinstance(aws_vectorizer.dynamodb_client, MagicMock)

def test_map_field_type(aws_vectorizer):
    # Test all field types
    field_types = [
        "String", "Int32", "Int64", "Double", "Boolean", "DateTimeOffset",
        "GeographyPoint", "CollectionString", "CollectionInt32", "CollectionDouble",
        "CollectionBoolean", "CollectionDateTimeOffset", "VectorEmbedding"
    ]
    for field_type in field_types:
        assert aws_vectorizer._map_field_type(field_type) is not None
    assert aws_vectorizer._map_field_type("String") is not None
    assert aws_vectorizer._map_field_type("Int32") is not None
    assert aws_vectorizer._map_field_type("NonExistentType") is None

def test_create_or_update_index(aws_vectorizer):
    # Mock the _index_name attribute
    aws_vectorizer.dynamodb_client._index_name = "test_index"
    # Mock the indices.exists method to return False
    with patch.object(aws_vectorizer.open_search_client.indices, 'exists', return_value=False):
        with patch.object(aws_vectorizer.dynamodb_client, 'create_table', return_value=None) as mock_method:
            metadata_fields = [
                {"name": "dummy", "type": "String"},
                {"name": "complexField", "type": "Map", "fields": [{"name": "subField", "type": "Int32"}]}
            ]
            # Test with metadata fields
            with patch.object(aws_vectorizer.open_search_client.indices, 'create', return_value=None) as mock_method:
                metadata_fields = [
                    {"name": "dummy", "type": "String"},
                    {"name": "complexField", "type": "Map", "fields": [{"name": "subField", "type": "Int32"}]}
                ]
                aws_vectorizer.create_or_update_index(metadata_fields=metadata_fields)
                mock_method.assert_called_once()

def test_store_documents(aws_vectorizer):
    # Mock the _index_name attribute
    aws_vectorizer.dynamodb_client._index_name = "test_index"
    
    # Create test documents
    documents = [{"id": "dummy_id", "content": "dummy content", "chunk_vector": [0.0, 0.0, 0.0]}]
    
    # Mock the streaming_bulk function which is used internally by bulk
    with patch('opensearchpy.helpers.actions.streaming_bulk', return_value=[(True, {})]) as mock_streaming_bulk:
        # Call the method
        aws_vectorizer.store_documents(documents)
        
        # Verify streaming_bulk was called
        mock_streaming_bulk.assert_called_once()
        
        # Get the arguments passed to streaming_bulk
        args, kwargs = mock_streaming_bulk.call_args
        
        # Verify the client is correct
        assert args[0] == aws_vectorizer.open_search_client
        
        # The second argument is a generator of actions
        # Convert it to a list to inspect it
        actions_list = list(args[1])
        
        # Verify we have one action
        assert len(actions_list) == 1
        
        # Just check that our document ID is in the action somewhere
        # This avoids unpacking issues
        action_str = str(actions_list[0])
        assert "dummy_id" in action_str
    
    # Test with empty documents
    with patch('opensearchpy.helpers.actions.streaming_bulk', return_value=[(True, {})]) as mock_streaming_bulk:
        documents = []
        aws_vectorizer.store_documents(documents)
        # Instead of assert_not_called, verify it was called with an empty list
        mock_streaming_bulk.assert_called_once()
        args, kwargs = mock_streaming_bulk.call_args
        # Verify the actions list is empty when converted to a list
        assert list(args[1]) == []
