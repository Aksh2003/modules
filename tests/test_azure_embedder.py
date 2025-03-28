import unittest
from unittest.mock import patch, MagicMock
from modules.azure_embedder.presidio_azure_embedder.main import AzureEmbedder

class TestAzureEmbedder(unittest.TestCase):

    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_connection_establishment(self, MockAzureOpenAIEmbeddings):
        # Mock the AzureOpenAIEmbeddings instance
        mock_instance = MockAzureOpenAIEmbeddings.return_value
        mock_instance.embed_query.return_value = [0.1, 0.2, 0.3]

        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint",
            "key": "test_key",
            "api_version": "v1"
        }

        embedder = AzureEmbedder(config)
        result = embedder.embed_text("test text")

        # Assert that the embed_query method was called
        mock_instance.embed_query.assert_called_once_with("test text")
        self.assertEqual(result, [0.1, 0.2, 0.3])

    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_credentials_usage(self, MockAzureOpenAIEmbeddings):
        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint",
            "key": "test_key",
            "api_version": "v1"
        }

        embedder = AzureEmbedder(config)

        # Assert that the AzureOpenAIEmbeddings was initialized with correct parameters
        MockAzureOpenAIEmbeddings.assert_called_once_with(
            azure_deployment="test_deployment",
            azure_endpoint="https://test.endpoint",
            api_key="test_key",
            openai_api_version="v1",
            dimensions=1536
        )

    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_embed_chunks(self, MockAzureOpenAIEmbeddings):
        # Mock the AzureOpenAIEmbeddings instance
        mock_instance = MockAzureOpenAIEmbeddings.return_value
        mock_instance.embed_query.side_effect = lambda text: [0.1, 0.2, 0.3] if text else Exception("Embedding error")

        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint",
            "key": "test_key",
            "api_version": "v1"
        }

        embedder = AzureEmbedder(config)
        chunks = ["test text", "", "another text"]
        valid_chunks, embeddings = embedder.embed_chunks(chunks)

        # Assert that the embed_query method was called for valid chunks
        mock_instance.embed_query.assert_any_call("test text")
        mock_instance.embed_query.assert_any_call("another text")
        self.assertEqual(valid_chunks, ["test text", "another text"])
        self.assertEqual(embeddings, [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]])
    
    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_embed_chunks_with_empty_string(self, MockAzureOpenAIEmbeddings):
        # Mock the AzureOpenAIEmbeddings instance
        mock_instance = MockAzureOpenAIEmbeddings.return_value
        
        config = {
            "deployment_name": "text-embedding-ada-002",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "2024-02-01"
        }
        
        embedder = AzureEmbedder(config)
        chunks = ["   ", "  \n  "]  # Only whitespace chunks
        valid_chunks, embeddings = embedder.embed_chunks(chunks)
        
        # Assert that embed_query was never called for whitespace-only chunks
        mock_instance.embed_query.assert_not_called()
        self.assertEqual(valid_chunks, [])
        self.assertEqual(embeddings, [])

    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_embed_chunks_with_exception(self, MockAzureOpenAIEmbeddings):
        # Mock the AzureOpenAIEmbeddings instance
        mock_instance = MockAzureOpenAIEmbeddings.return_value
        mock_instance.embed_query.side_effect = Exception("Test exception")
        
        config = {
            "deployment_name": "text-embedding-ada-002",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "2024-02-01"
        }
        
        embedder = AzureEmbedder(config)
        chunks = ["test text"]
        valid_chunks, embeddings = embedder.embed_chunks(chunks)
        
        # Assert that embed_query was called but exception was handled
        mock_instance.embed_query.assert_called_once_with("test text")
        self.assertEqual(valid_chunks, [])
        self.assertEqual(embeddings, [])

    @patch('modules.azure_embedder.presidio_azure_embedder.main.AzureOpenAIEmbeddings')
    def test_embed_text_returns_none(self, MockAzureOpenAIEmbeddings):
        # Mock the AzureOpenAIEmbeddings instance
        mock_instance = MockAzureOpenAIEmbeddings.return_value
        mock_instance.embed_query.return_value = None
        
        config = {
            "deployment_name": "text-embedding-ada-002",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "2024-02-01"
        }
        
        embedder = AzureEmbedder(config)
        chunks = ["test text"]
        valid_chunks, embeddings = embedder.embed_chunks(chunks)
        
        # Assert that embed_query was called but None result was filtered
        mock_instance.embed_query.assert_called_once_with("test text")
        self.assertEqual(valid_chunks, [])
        self.assertEqual(embeddings, [])

