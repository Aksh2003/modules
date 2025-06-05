import unittest
from unittest.mock import patch, MagicMock

from modules.huggingface_embedder.presidio_huggingface_embedder.main import HuggingfaceEmbedder


class TestHFEmbedder(unittest.TestCase):

    def test_initialization(self):
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
            "model_kwargs": {"device": "cpu"},
            "encode_kwargs": {"normalize_embeddings": False}
        }
        model = HuggingfaceEmbedder(config)
        self.assertEqual(model._model.model_name, "BAAI/bge-base-en-v1.5")
        self.assertEqual(model._model.model_kwargs, {"device": "cpu"})
        self.assertEqual(model._model.encode_kwargs, {"normalize_embeddings": False})

    def test_initialization_with_defaults(self):
        config = {
            "model_name": "BAAI/bge-base-en-v1.5",
        }
        model = HuggingfaceEmbedder(config)
        self.assertEqual(model._model.model_kwargs, {"device": "cpu"})
        self.assertEqual(model._model.encode_kwargs, {"normalize_embeddings": True})

    @patch('modules.huggingface_embedder.presidio_huggingface_embedder.main.HuggingFaceEmbeddings.embed_documents')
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
        model = HuggingfaceEmbedder(config)

        # Test embed_documents method
        texts = ["This is a test", "Another test sentence"]
        embeddings = model._model.embed_documents(texts)

        # Verify embed_documents was called with correct parameters
        mock_embed_documents.assert_called_once_with(texts)
        self.assertEqual(embeddings, mock_response)

    @patch('modules.huggingface_embedder.presidio_huggingface_embedder.main.HuggingFaceEmbeddings.embed_query')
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
        model = HuggingfaceEmbedder(config)

        # Test embed_query method
        query = "What is machine learning?"
        embedding = model.embed_text(query)

        # Verify embed_query was called with correct parameters
        mock_embed_query.assert_called_once_with(query)
        self.assertEqual(embedding, mock_response)


if __name__ == "__main__":
    unittest.main()