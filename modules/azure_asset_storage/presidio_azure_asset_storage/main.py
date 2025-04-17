from azure.storage.blob import (
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
    BlobSasPermissions
)
from datetime import datetime, timedelta

class AzureAssetStorage:
    """Service to handle client asset storage in Azure Blob."""

    def __init__(self, config):
        """Initialize Azure Blob connection."""
        try:
            self.container_name = config["container_name"]
            connection_string = config["connection_string"]
            self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
            self.container_client = self.blob_service_client.get_container_client(self.container_name)
            print("Azure Blob initialized successfully.")
        except Exception as e:
            raise Exception(f"Error initializing Azure Blob: {str(e)}")

    def upload_logo(self, client_id: str, light_theme_logo: bytes, dark_theme_logo: bytes):
        """Upload light and dark theme logos."""
        try:
            light_logo_key = f"clients/{client_id}/logos/light_logo.png"
            dark_logo_key = f"clients/{client_id}/logos/dark_logo.png"

            self.container_client.upload_blob(
                name=light_logo_key,
                data=light_theme_logo,
                overwrite=True,
                content_settings=ContentSettings(content_type='image/png')
            )
            self.container_client.upload_blob(
                name=dark_logo_key,
                data=dark_theme_logo,
                overwrite=True,
                content_settings=ContentSettings(content_type='image/png')
            )

            light_logo_url = f"{self.container_name}#{light_logo_key}"
            dark_logo_url = f"{self.container_name}#{dark_logo_key}"

            return light_logo_url, dark_logo_url
        except Exception as e:
            raise Exception(f"Error uploading logos to Azure Blob: {str(e)}")

    def generate_access_url(self, logo_url: str):
        """Generate a SAS URL to access a blob."""
        try:
            container_name, blob_path = logo_url.split("#", 1)
            blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob_path)

            sas_token = generate_blob_sas(
                account_name=blob_client.account_name,
                container_name=container_name,
                blob_name=blob_path,
                account_key=self.blob_service_client.credential.account_key,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.utcnow() + timedelta(hours=24)
            )

            return f"{blob_client.url}?{sas_token}"
        except Exception as e:
            raise Exception(f"Error generating SAS URL: {str(e)}")

    def upload_files(self, file_key: str, file_content: bytes, content_type: str):
        """Upload a generic file to Azure Blob."""
        try:
            blob_client = self.container_client.get_blob_client(file_key)
            blob_client.upload_blob(
                data=file_content,
                overwrite=True,
                content_settings=ContentSettings(content_type=content_type)
            )

            # Format Azure Blob URL for Azure console
            account_name = self.blob_service_client.account_name
            container_name = self.container_client.container_name
            blob_name = file_key
            blob_url = f"https://{account_name}.blob.core.windows.net/{container_name}/{blob_name}"

            return blob_url
        except Exception as e:
            raise Exception(f"Error uploading file to Azure Blob: {str(e)}")
