import unittest
from unittest.mock import patch, MagicMock

from modules.hf_embedder.presidio_hf_embedder.main import HFEmbedder


class TestHFEmbedder(unittest.TestCase):

    def test_initialization(self):
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
            "model_kwargs": {"device": "cpu"},
            "encode_kwargs": {"normalize_embeddings": False}
        }
        model = HFEmbedder(config)
        self.assertEqual(model.model_name, "BAAI/bge-base-en-v1.5")
        self.assertEqual(model.model_kwargs, {"device": "cpu"})
        self.assertEqual(model.encode_kwargs, {"normalize_embeddings": False})

    def test_initialization_with_defaults(self):
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
        }
        model = HFEmbedder(config)
        self.assertEqual(model.model_kwargs, {"device": "cpu"})
        self.assertEqual(model.encode_kwargs, {"normalize_embeddings": True})

    @patch('modules.hf_embedder.presidio_hf_embedder.main.HuggingFaceEmbeddings.embed_documents')
    def test_embed_documents_method(self, mock_embed_documents):
        # Setup mock response
        mock_response = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
        mock_embed_documents.return_value = mock_response

        # Initialize model
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
            "model_kwargs": {"device": "cpu"},
            "encode_kwargs": {"normalize_embeddings": False}
        }
        model = HFEmbedder(config)

        # Test embed_documents method
        texts = ["This is a test", "Another test sentence"]
        embeddings = model.embed_documents(texts)

        # Verify embed_documents was called with correct parameters
        mock_embed_documents.assert_called_once_with(texts)
        self.assertEqual(embeddings, mock_response)

    @patch('modules.hf_embedder.presidio_hf_embedder.main.HuggingFaceEmbeddings.embed_query', autospec=True)
    def test_embed_query_method(self, mock_embed_query):
        # Setup mock response
        mock_response = [0.1, 0.2, 0.3, 0.4]
        mock_embed_query.return_value = mock_response

        # Initialize model
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
            "model_kwargs": {"device": "cpu"},
            "encode_kwargs": {"normalize_embeddings": False}
        }
        model = HFEmbedder(config)

        # Test embed_query method
        query = "What is machine learning?"
        embedding = model.embed_query(query)

        # Verify embed_query was called with correct parameters
        mock_embed_query.assert_called_once_with(query)
        self.assertEqual(embedding, mock_response)


if __name__ == "__main__":
    unittest.main()