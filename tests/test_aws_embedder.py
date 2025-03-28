import unittest
import json
from unittest.mock import patch, MagicMock
from modules.aws_embedder.presidio_aws_embedder.main import AwsEmbedder

class TestAwsEmbedder(unittest.TestCase):

    @patch('modules.aws_embedder.presidio_aws_embedder.main.boto3.client')
    def test_connection_establishment(self, MockBotoClient):
        # Mock the boto3 client instance
        mock_instance = MockBotoClient.return_value
        mock_instance.invoke_model.return_value = {
            "body": MagicMock(read=MagicMock(return_value=b'{"embedding": [0.1, 0.2, 0.3]}'))
        }

        config = {
            "model_region": "us-west-2",
            "model_id": "test_model"
        }

        embedder = AwsEmbedder(config)
        result = embedder.embed_text("test text")

        # Assert that the invoke_model method was called
        mock_instance.invoke_model.assert_called_once_with(
            body='{"inputText": "test text"}',
            modelId="test_model"
        )
        self.assertEqual(result, [0.1, 0.2, 0.3])

    @patch('modules.aws_embedder.presidio_aws_embedder.main.boto3.client')
    def test_credentials_usage(self, MockBotoClient):
        config = {
            "model_region": "us-west-2",
            "model_id": "test_model",
            "key_id": "test_key_id",
            "secret_access_key": "test_secret_key",
            "session_token": "test_session_token"
        }

        embedder = AwsEmbedder(config)

        # Assert that the boto3 client was initialized with correct parameters
        MockBotoClient.assert_called_once_with(
            "bedrock-runtime",
            region_name="us-west-2",
            aws_access_key_id="test_key_id",
            aws_secret_access_key="test_secret_key",
            aws_session_token="test_session_token"
        )

    @patch('modules.aws_embedder.presidio_aws_embedder.main.boto3.client')
    def test_embed_chunks(self, MockBotoClient):
        # Mock the boto3 client instance
        mock_instance = MockBotoClient.return_value
        mock_instance.invoke_model.side_effect = lambda body, modelId: {
            "body": MagicMock(read=MagicMock(return_value=b'{"embedding": [0.1, 0.2, 0.3]}'))
        } if json.loads(body)["inputText"] else Exception("Embedding error")

        config = {
            "model_region": "us-west-2",
            "model_id": "test_model"
        }

        embedder = AwsEmbedder(config)
        chunks = ["test text", "", "another text"]
        valid_chunks, embeddings = embedder.embed_chunks(chunks)

        # Assert that the invoke_model method was called for valid chunks
        mock_instance.invoke_model.assert_any_call(
            body='{"inputText": "test text"}',
            modelId="test_model"
        )
        mock_instance.invoke_model.assert_any_call(
            body='{"inputText": "another text"}',
            modelId="test_model"
        )
        self.assertEqual(valid_chunks, ["test text", "another text"])
        self.assertEqual(embeddings, [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]])
