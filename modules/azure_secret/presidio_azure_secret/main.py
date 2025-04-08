from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from azure.core.exceptions import ResourceNotFoundError
import json

class SecretStore:
    def __init__(self, keyvault_name, region="eastus"):
        """
        Initialize Azure Key Vault client.

        :param keyvault_name: The name of the Azure Key Vault.
        :param region: The Azure region (default: East US).
        """
        self.keyvault_name = keyvault_name
        self.region = region
        self.vault_url = f"https://{keyvault_name}.vault.azure.net/"
        print(f"Connecting to Key Vault '{keyvault_name}' in {region}...")

        # Use DefaultAzureCredential for authentication
        self.credential = DefaultAzureCredential()
        self.client = SecretClient(vault_url=self.vault_url, credential=self.credential)

    def store_secret(self, secret_name, secret_value):
        """Store a secret in Azure Key Vault."""
        try:
            response = self.client.set_secret(secret_name, secret_value)
            print(f"Secret '{secret_name}' stored successfully.")
            return response
        except Exception as e:
            print(f"Error storing secret: {e}")
            return None

    def get_secret(self, secret_name):
        """Retrieve a secret from Azure Key Vault and parse as JSON."""
        try:
            response = self.client.get_secret(secret_name)
            secret_value = response.value
            # Try to parse as JSON
            try:
                json_value = json.loads(secret_value)
                return json_value
            except json.JSONDecodeError:
                # If not valid JSON, return the original string
                return secret_value
                
        except ResourceNotFoundError:
            print(f"Secret '{secret_name}' not found.")
            return None

    def update_secret(self, secret_name, new_value):
        """Update an existing secret in Azure Key Vault."""
        return self.store_secret(secret_name, new_value)

    def delete_secret(self, secret_name):
        """Delete a secret from Azure Key Vault."""
        try:
            response = self.client.begin_delete_secret(secret_name)
            print(f"Secret '{secret_name}' deletion initiated.")
            return response.result()
        except Exception as e:
            print(f"Error deleting secret: {e}")
            return None