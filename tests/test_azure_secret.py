import unittest
from unittest.mock import patch, MagicMock
from azure.core.exceptions import ResourceNotFoundError
from modules.azure_secret.presidio_azure_secret.main import SecretStore

class TestAzureSecretStore(unittest.TestCase):
    @patch('modules.azure_secret.presidio_azure_secret.main.SecretClient')
    def setUp(self, mock_secret_client):
        self.mock_client = MagicMock()
        mock_secret_client.return_value = self.mock_client
        self.secret_store = SecretStore(keyvault_name="test-vault")
    def test_initialization(self):
        # Test the initialization of the SecretStore
        self.assertEqual(self.secret_store.keyvault_name, "test-vault")
        self.assertEqual(self.secret_store.region, "eastus")
        self.assertEqual(self.secret_store.vault_url, "https://test-vault.vault.azure.net/")
    def test_get_secret(self):
    # Test exception handling for not found secret
        self.mock_client.get_secret.side_effect = ResourceNotFoundError("Secret not found")
        secret = self.secret_store.get_secret('test_secret')
        self.assertIsNone(secret)

        # Reset the mock and set a new return value
        self.mock_client.get_secret.side_effect = None
        self.mock_client.get_secret.return_value = MagicMock(value='value')
        secret = self.secret_store.get_secret('test_secret')
        self.assertEqual(secret, 'value')

    def test_store_secret(self):
        # Test exception handling
        self.mock_client.set_secret.side_effect = Exception("Error storing secret")
        response = self.secret_store.store_secret('test_secret', 'value')
        self.assertIsNone(response)

        # Reset the mock and set a new return value
        self.mock_client.set_secret.side_effect = None
        mock_response = MagicMock()
        mock_response.name = 'test_secret'
        self.mock_client.set_secret.return_value = mock_response
        response = self.secret_store.store_secret('test_secret', 'value')
        self.assertEqual(response.name, 'test_secret')

    def test_update_secret(self):
        mock_response = MagicMock()
        mock_response.result.return_value.name = 'test_secret'
        self.mock_client.set_secret.return_value = mock_response
        response = self.secret_store.update_secret('test_secret', 'new_value')
        self.assertEqual(response.result().name, 'test_secret')

    def test_delete_secret(self):
        mock_response = MagicMock()
        mock_response.result.return_value.name = 'test_secret'
        self.mock_client.begin_delete_secret.return_value = mock_response
        response = self.secret_store.delete_secret('test_secret')
        self.assertIsNotNone(response)


    

if __name__ == '__main__':
    unittest.main()
