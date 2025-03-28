import pytest
from unittest.mock import patch, MagicMock
from modules.opensearch.presidio_opensearch.main import OpensearchVectorSearch
from opensearchpy import RequestsHttpConnection


@pytest.fixture
def config():
    return {
        "host": "localhost",
        "username": "user",
        "password": "pass",
        "index_name": "test_index"
    }

def test_opensearch_initialization(config):
    with patch('modules.opensearch.presidio_opensearch.main.OpenSearch') as mock_opensearch:
        opensearch = OpensearchVectorSearch(config)
        assert opensearch is not None
        mock_opensearch.assert_called_once_with(
            hosts=[{"host": config["host"], "port": 443}],
            http_auth=(config["username"], config["password"]),
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection
        )

def test_vector_search_no_query_vector(config):
    opensearch = OpensearchVectorSearch(config)
    result = opensearch.vector_search()
    assert result == []

def test_vector_search_with_query_vector(config):
    opensearch = OpensearchVectorSearch(config)
    mock_response = {
        "hits": {
            "hits": [
                {
                    "_id": "1",
                    "_source": {"content": "test content", "metadata": {"key": "value"}},
                    "_score": 0.9
                }
            ]
        }
    }
    with patch.object(opensearch.client, 'search', return_value=mock_response):
        result = opensearch.vector_search(query_vector=[0.1, 0.2, 0.3], k_nearest=1)
        assert len(result) == 1
        assert result[0]["id"] == "1"
        assert result[0]["content"] == "test content"
        assert result[0]["metadata"] == {"key": "value"}
        assert result[0]["score"] == 0.9

def test_vector_search_exception_handling(config):
    opensearch = OpensearchVectorSearch(config)
    with patch.object(opensearch.client, 'search', side_effect=Exception("Test exception")):
        result = opensearch.vector_search(query_vector=[0.1, 0.2, 0.3])
        assert result == []


def test_get_by_id(config):
    opensearch = OpensearchVectorSearch(config)
    mock_response = {"_source": {"content": "test content"}}
    with patch.object(opensearch.client, 'get', return_value=mock_response):
        with patch.object(opensearch, 'index_name', config["index_name"], create=True):
            result = opensearch.get_by_id("test_id")
            assert result == {"content": "test content"}

def test_get_by_id_exception_handling(config):
    opensearch = OpensearchVectorSearch(config)
    with patch.object(opensearch.client, 'get', side_effect=Exception("Test exception")):
        result = opensearch.get_by_id("test_id")
        assert result is None

def test_contains_value_in_key(config):
    opensearch = OpensearchVectorSearch(config)
    mock_response = {
        "hits": {
            "hits": [
                {"_source": {"content": "test content"}}
            ]
        }
    }
    with patch.object(opensearch.client, 'search', return_value=mock_response):
        # Fix: Use config["index_name"] instead of index_name
        with patch.object(opensearch, 'index_name', config["index_name"], create=True):
            result = opensearch.contains_value_in_key("test_key", "test_value")
            assert result == [{"content": "test content"}]


