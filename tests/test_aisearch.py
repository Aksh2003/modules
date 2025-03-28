import pytest
from unittest.mock import patch, MagicMock
from modules.aisearch.presidio_aisearch.main import AisearchVectorSearch

def test_aisearch_initialization():
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://localhost"}
    aisearch = AisearchVectorSearch(config)
    assert aisearch is not None

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_vector_search_no_query_vector(mock_search_client):
    mock_instance = MagicMock()
    mock_instance.search.return_value = []
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.vector_search()
    assert result == []

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_vector_search_invalid_query_vector(mock_search_client):
    mock_instance = MagicMock()
    mock_instance.search.return_value = []
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.vector_search(query_vector="invalid", k_nearest=2)
    assert result == []

    mock_instance = MagicMock()
    mock_instance.search.return_value = []
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.vector_search()
    assert result == []

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_vector_search_normalization(mock_search_client):
    # Configure the mock
    mock_instance = MagicMock()
    mock_instance.search.return_value = [{'id': '1', 'content': 'test content', 'metadata': {}, '@search.score': 0.9}]
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.vector_search(query_vector=[0.1, 0.2, 0.3], k_nearest=2)
    assert isinstance(result, list)
    for item in result:
        assert "id" in item
        assert "content" in item
        assert "metadata" in item
        assert "score" in item

    # Configure the mock
    mock_instance = MagicMock()
    mock_instance.search.return_value = [{'id': '1', 'content': 'test content'}]
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.vector_search(query_vector=[0.1, 0.2, 0.3], k_nearest=2)
    assert isinstance(result, list)

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_get_by_id(mock_search_client):
    mock_instance = MagicMock()
    mock_instance.get_document.return_value = None
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = aisearch.get_by_id("test_id")
    assert result is None


@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_vector_search_exception_handling(mock_search_client):
    mock_instance = MagicMock()
    mock_instance.search.side_effect = Exception("Expected exception message")
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    try:
        result = aisearch.vector_search(query_vector="invalid", k_nearest="invalid")
    except Exception as e:
        assert str(e) == "Expected exception message"

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_get_by_id_exception_handling(mock_search_client):
    mock_instance = MagicMock()
    mock_instance.get_document.side_effect = Exception("Expected exception message")
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    try:
        result = aisearch.get_by_id("invalid_id")
    except Exception as e:
        assert str(e) == "Expected exception message"

@patch('modules.aisearch.presidio_aisearch.main.SearchClient')
def test_contains_value_in_key(mock_search_client):
    # Configure the mock
    mock_instance = MagicMock()
    mock_instance.search.return_value = [{'id': '1', 'content': 'test content'}]
    mock_search_client.return_value = mock_instance
    
    config = {"index_name": "test_index", "ai_search_key": "key", "ai_search_endpoint": "https://endpoint"}
    aisearch = AisearchVectorSearch(config)
    result = list(aisearch.contains_value_in_key("key", "value"))
    assert isinstance(result, list)
