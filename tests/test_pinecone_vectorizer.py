import pytest
from unittest.mock import patch, MagicMock
from modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main import PineconeVectorizer

@pytest.fixture
def config():
    return {
        "api_key": "test_api_key",
        "index_name": "test_index"
    }

@pytest.fixture
def test_documents():
    return [
        {
            "id": "doc1",
            "content": "This is test document 1",
            "chunk_vector": [0.1] * 1536,
            "metadata": {"source": "test", "category": "A"}
        },
        {
            "id": "doc2",
            "content": "This is test document 2",
            "chunk_vector": [0.2] * 1536,
            "metadata": {"source": "test", "category": "B"}
        }
    ]

def test_initialization(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone:
        # Set up mock to simulate index already exists
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        vectorizer = PineconeVectorizer(config)
        
        # Verify Pinecone was initialized with the API key
        mock_pinecone.assert_called_once_with(api_key=config["api_key"])
        
        # Verify the index was retrieved
        mock_pinecone.return_value.Index.assert_called_once_with(config["index_name"])

def test_initialization_create_index(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone, \
         patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.ServerlessSpec') as mock_spec:
        
        # Set up mock to simulate index doesn't exist
        mock_pinecone.return_value.list_indexes.return_value = []
        
        # Create the vectorizer
        vectorizer = PineconeVectorizer(config)
        
        # Verify create_index was called
        mock_pinecone.return_value.create_index.assert_called_once()
        
        # Verify the index was fetched after creation
        mock_pinecone.return_value.Index.assert_called_once_with(config["index_name"])

def test_create_or_update_index(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone, \
         patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.ServerlessSpec') as mock_spec:
        
        # Set up mock to simulate index doesn't exist
        mock_pinecone.return_value.list_indexes.return_value = []
        
        # Create the vectorizer
        vectorizer = PineconeVectorizer(config)
        
        # Call create_or_update_index explicitly
        vectorizer.create_or_update_index()
        
        # Verify create_index was called
        mock_pinecone.return_value.create_index.assert_called()
        
        # Reset mock and try again, but index exists
        mock_pinecone.reset_mock()
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        vectorizer.create_or_update_index()
        
        # Verify create_index was not called this time
        mock_pinecone.return_value.create_index.assert_not_called()

def test_store_documents(config, test_documents):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone, \
         patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.time.sleep') as mock_sleep:
        
        # Set up mock to simulate index exists
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        # Set up mock index
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Create the vectorizer
        vectorizer = PineconeVectorizer(config)
        
        # Store the test documents
        vectorizer.store_documents(test_documents)
        
        # Verify upsert was called with correct arguments
        mock_index.upsert.assert_called()
        
        # Extract the upsert calls
        call_args = mock_index.upsert.call_args_list
        
        # There should be at least one call (could be batched)
        assert len(call_args) > 0
        
        # Get the namespace used
        for args, kwargs in call_args:
            assert kwargs["namespace"] == config["index_name"]
            
        # Verify time.sleep was called (for indexing delay)
        mock_sleep.assert_called_once()

def test_store_documents_empty(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone:
        # Set up mock to simulate index exists
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        # Set up mock index
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Create the vectorizer
        vectorizer = PineconeVectorizer(config)
        
        # Store empty document list
        vectorizer.store_documents([])
        
        # Verify upsert was not called
        mock_index.upsert.assert_not_called()

def test_store_documents_batching(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone, \
         patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.time.sleep') as mock_sleep:
        
        # Set up mock to simulate index exists
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        # Set up mock index
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Create the vectorizer
        vectorizer = PineconeVectorizer(config)
        
        # Create a large number of documents to test batching
        documents = []
        for i in range(250):  # More than the batch size of 100
            documents.append({
                "id": f"doc{i}",
                "content": f"This is test document {i}",
                "chunk_vector": [0.1] * 1536,
                "metadata": {"source": "test"}
            })
        
        # Store the documents
        vectorizer.store_documents(documents)
        
        # Verify upsert was called multiple times (for batching)
        assert mock_index.upsert.call_count >= 3  # At least 3 batches (250 / 100)

def test_map_field_type():
    # Initialize vectorizer just to access the method
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        vectorizer = PineconeVectorizer({"api_key": "test", "index_name": "test"})
        
        # Test various field types
        assert vectorizer._map_field_type("String") == str
        assert vectorizer._map_field_type("Int32") == int
        assert vectorizer._map_field_type("Int64") == int
        assert vectorizer._map_field_type("Double") == float
        assert vectorizer._map_field_type("Boolean") == bool
        assert vectorizer._map_field_type("DateTimeOffset") == str
        assert vectorizer._map_field_type("CollectionString") == list
        
        # Test unknown field type
        assert vectorizer._map_field_type("Unknown") == str  # Default to str

def test_error_handling_create_index(config):
    with patch('modules.pinecone_vectorizer.presidio_pinecone_vectorizer.main.Pinecone') as mock_pinecone:
        # Set up mock to simulate index doesn't exist
        mock_pinecone.return_value.list_indexes.return_value = []
        
        # Make create_index raise an exception
        mock_pinecone.return_value.create_index.side_effect = Exception("Test error")
        
        # This should raise the exception
        with pytest.raises(Exception) as excinfo:
            vectorizer = PineconeVectorizer(config)
        
        assert "Test error" in str(excinfo.value) 