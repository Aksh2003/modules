import pytest
from unittest.mock import patch, MagicMock
from modules.pinecone.presidio_pinecone.main import PineconeVectorSearch

@pytest.fixture
def config():
    return {
        "api_key": "test_api_key",
        "index_name": "test_index"
    }

@pytest.fixture
def mock_pinecone_response():
    # Create mock match results
    mock_match1 = MagicMock()
    mock_match1.id = "doc1"
    mock_match1.score = 0.95
    mock_match1.metadata = {"content": "Test content 1", "category": "Technology"}
    
    mock_match2 = MagicMock()
    mock_match2.id = "doc2"
    mock_match2.score = 0.85
    mock_match2.metadata = {"content": "Test content 2", "tags": ["AI", "ML"]}
    
    # Create mock search response
    mock_response = MagicMock()
    mock_response.matches = [mock_match1, mock_match2]
    
    return mock_response

def test_initialization(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        search = PineconeVectorSearch(config)
        
        assert search is not None
        mock_pinecone.assert_called_once_with(api_key="test_api_key")
        mock_pinecone.return_value.Index.assert_called_once_with("test_index")

def test_vector_search_no_query_vector(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        
        search = PineconeVectorSearch(config)
        result = search.vector_search()
        
        assert result == []

def test_vector_search_with_query(config, mock_pinecone_response):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        mock_index.query.return_value = mock_pinecone_response
        
        search = PineconeVectorSearch(config)
        query_vector = [0.1] * 1536
        results = search.vector_search(query_vector=query_vector, k_nearest=2)
        
        # Check if query was called correctly
        mock_index.query.assert_called_once_with(
            vector=query_vector, 
            top_k=2, 
            include_metadata=True,
            namespace="test_index"
        )
        
        # Verify results
        assert len(results) == 2
        assert results[0]["id"] == "doc1"
        assert results[0]["content"] == "Test content 1"
        assert results[0]["metadata"]["category"] == "Technology"
        assert results[0]["score"] == 0.95

def test_vector_search_exception_handling(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        mock_index.query.side_effect = Exception("Test exception")
        
        search = PineconeVectorSearch(config)
        results = search.vector_search(query_vector=[0.1] * 1536, k_nearest=2)
        
        assert results == []

def test_get_by_id(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Mock fetch response
        mock_vector = MagicMock()
        mock_vector.metadata = {"content": "Test document", "category": "Technology"}
        mock_vector.values = [0.1] * 1536
        
        mock_response = MagicMock()
        mock_response.vectors = {"doc1": mock_vector}
        
        mock_index.fetch.return_value = mock_response
        
        search = PineconeVectorSearch(config)
        result = search.get_by_id("doc1")
        
        mock_index.fetch.assert_called_once_with(ids=["doc1"], namespace="test_index")
        
        assert result["id"] == "doc1"
        assert result["content"] == "Test document"
        assert result["metadata"]["category"] == "Technology"
        assert len(result["vector"]) == 1536

def test_get_by_id_not_found(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Mock empty response
        mock_response = MagicMock()
        mock_response.vectors = {}
        
        mock_index.fetch.return_value = mock_response
        
        search = PineconeVectorSearch(config)
        result = search.get_by_id("non_existent_id")
        
        assert result is None

def test_contains_value_in_key(config, mock_pinecone_response):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        mock_index.query.return_value = mock_pinecone_response
        
        search = PineconeVectorSearch(config)
        results = search.contains_value_in_key("tags", "AI")
        
        # The query should be performed with a zero vector to match all docs
        mock_index.query.assert_called_once()
        
        # Only doc2 has the tag "AI"
        assert len(results) == 1
        assert results[0]["id"] == "doc2"
        assert "AI" in results[0]["metadata"]["tags"]

def test_contains_value_in_key_no_matches(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        
        # Create response with no matches for the tag
        mock_match = MagicMock()
        mock_match.id = "doc1" 
        mock_match.metadata = {"content": "Test content", "tags": ["ML"]}
        
        mock_response = MagicMock()
        mock_response.matches = [mock_match]
        
        mock_index.query.return_value = mock_response
        
        search = PineconeVectorSearch(config)
        results = search.contains_value_in_key("tags", "AI")
        
        assert results == []

def test_contains_value_in_key_exception_handling(config):
    with patch('modules.pinecone.presidio_pinecone.main.Pinecone') as mock_pinecone:
        mock_pinecone.return_value.list_indexes.return_value = [{"name": "test_index"}]
        mock_index = mock_pinecone.return_value.Index.return_value
        mock_index.query.side_effect = Exception("Test exception")
        
        search = PineconeVectorSearch(config)
        results = search.contains_value_in_key("tags", "AI")
        
        assert results == [] 