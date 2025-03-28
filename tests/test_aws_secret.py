import unittest
from unittest.mock import patch, MagicMock
from botocore.exceptions import BotoCoreError, ClientError
from modules.aws_secret.presidio_aws_secret.main import SecretStore

class TestAWSSecretStore(unittest.TestCase):
    @patch('modules.aws_secret.presidio_aws_secret.main.boto3.client')
    def setUp(self, mock_boto_client):
        self.mock_client = MagicMock()
        mock_boto_client.return_value = self.mock_client
        self.secret_store = SecretStore(region_name="us-west-2")

    def test_initialization(self):
        """Test that the SecretStore initializes correctly with the specified region."""
        with patch('modules.aws_secret.presidio_aws_secret.main.boto3.client') as mock_boto_client:
            secret_store = SecretStore(region_name="us-west-2")
            mock_boto_client.assert_called_once_with("secretsmanager", region_name="us-west-2")

    def test_store_secret_success(self):
        """Test successful creation of a new secret."""
        mock_response = {'Name': 'test_secret', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.create_secret.return_value = mock_response
        
        response = self.secret_store.store_secret('test_secret', {'key': 'value'})
        
        self.mock_client.create_secret.assert_called_once_with(
            Name='test_secret',
            SecretString='{"key": "value"}'
        )
        self.assertEqual(response, mock_response)

    def test_store_secret_already_exists(self):
        """Test handling of ResourceExistsException when storing a secret."""
        # Set up create_secret to raise ResourceExistsException
        self.mock_client.create_secret.side_effect = ClientError(
            {"Error": {"Code": "ResourceExistsException", "Message": "Secret already exists"}},
            "create_secret"
        )
        
        # Set up update_secret to return a successful response
        mock_update_response = {'Name': 'test_secret', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.update_secret.return_value = mock_update_response
        
        response = self.secret_store.store_secret('test_secret', {'key': 'value'})
        
        # Verify create_secret was called
        self.mock_client.create_secret.assert_called_once()
        
        # Verify update_secret was called as a fallback
        self.mock_client.update_secret.assert_called_once_with(
            SecretId='test_secret',
            SecretString='{"key": "value"}'
        )
        
        # Verify the response is from update_secret
        self.assertEqual(response, mock_update_response)

    def test_store_secret_other_error(self):
        """Test handling of other ClientError exceptions when storing a secret."""
        # Set up create_secret to raise a different ClientError
        self.mock_client.create_secret.side_effect = ClientError(
            {"Error": {"Code": "InternalServiceError", "Message": "Internal error"}},
            "create_secret"
        )
        
        response = self.secret_store.store_secret('test_secret', {'key': 'value'})
        
        # Verify create_secret was called
        self.mock_client.create_secret.assert_called_once()
        
        # Verify update_secret was not called
        self.mock_client.update_secret.assert_not_called()
        
        # Verify None is returned for the error case
        self.assertIsNone(response)

    def test_update_secret_success(self):
        """Test successful update of an existing secret."""
        mock_response = {'Name': 'test_secret', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.update_secret.return_value = mock_response
        
        response = self.secret_store.update_secret('test_secret', {'key': 'new_value'})
        
        self.mock_client.update_secret.assert_called_once_with(
            SecretId='test_secret',
            SecretString='{"key": "new_value"}'
        )
        self.assertEqual(response, mock_response)

    def test_update_secret_error(self):
        """Test handling of errors when updating a secret."""
        self.mock_client.update_secret.side_effect = BotoCoreError()
        
        response = self.secret_store.update_secret('test_secret', {'key': 'new_value'})
        
        self.mock_client.update_secret.assert_called_once()
        self.assertIsNone(response)

    def test_get_secret_success(self):
        """Test successful retrieval of a secret."""
        mock_response = {'SecretString': '{"key": "value"}', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.get_secret_value.return_value = mock_response
        
        secret = self.secret_store.get_secret('test_secret')
        
        self.mock_client.get_secret_value.assert_called_once_with(SecretId='test_secret')
        self.assertEqual(secret, {'key': 'value'})

    def test_get_secret_error(self):
        """Test handling of errors when retrieving a secret."""
        self.mock_client.get_secret_value.side_effect = BotoCoreError()
        
        secret = self.secret_store.get_secret('test_secret')
        
        self.mock_client.get_secret_value.assert_called_once()
        self.assertIsNone(secret)

    def test_delete_secret_success_with_recovery(self):
        """Test successful deletion of a secret with recovery window."""
        mock_response = {'Name': 'test_secret', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.delete_secret.return_value = mock_response
        
        response = self.secret_store.delete_secret('test_secret', force_delete=False)
        
        self.mock_client.delete_secret.assert_called_once_with(
            SecretId='test_secret',
            ForceDeleteWithoutRecovery=False
        )
        self.assertEqual(response, mock_response)

    def test_delete_secret_success_force_delete(self):
        """Test successful forced deletion of a secret."""
        mock_response = {'Name': 'test_secret', 'ARN': 'arn:aws:secretsmanager:test'}
        self.mock_client.delete_secret.return_value = mock_response
        
        response = self.secret_store.delete_secret('test_secret', force_delete=True)
        
        self.mock_client.delete_secret.assert_called_once_with(
            SecretId='test_secret',
            ForceDeleteWithoutRecovery=True
        )
        self.assertEqual(response, mock_response)

    def test_delete_secret_error(self):
        """Test handling of errors when deleting a secret."""
        self.mock_client.delete_secret.side_effect = BotoCoreError()
        
        response = self.secret_store.delete_secret('test_secret')
        
        self.mock_client.delete_secret.assert_called_once()
        self.assertIsNone(response)

if __name__ == '__main__':
    unittest.main()
