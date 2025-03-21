from typing import Any, Dict, List, Optional, Tuple
from azure.core.exceptions import ResourceNotFoundError, ServiceRequestError, AzureError
from azure.storage.blob import BlobServiceClient
from fastapi import UploadFile, HTTPException
import io
import os

def _connect(config):
    """Establish connection to Azure Blob Storage."""
    try:
        connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")

        if isinstance(config, dict):
            container_name = config.get("container_name", "")
            if not connection_string:
                connection_string = config.get("connection_string", "")

        if not connection_string or not container_name:
            raise HTTPException(status_code=400, detail="Missing required parameters: connection_string or container_name")

        blob_service_client = BlobServiceClient.from_connection_string(connection_string)

        return blob_service_client.get_container_client(container_name)

    except ResourceNotFoundError:
        raise HTTPException(status_code=404, detail=f"Container '{container_name}' not found")
    except ServiceRequestError:
        raise HTTPException(status_code=500, detail="Error connecting to Azure Blob Storage")
    except AzureError as e:
        raise HTTPException(status_code=500, detail=f"Azure Blob Storage error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

def _list_blobs(container_client, prefix: Optional[str] = None, extensions: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """List blobs in the container with optional filtering by prefix and file extensions."""
    if extensions is None:
        extensions = {"pdf", "docx", "xlsx", "zip", "txt", "csv", "log"}

    try:
        all_blobs = list(container_client.list_blobs(name_starts_with=prefix if prefix else ""))
        filtered_blobs = [
            blob for blob in all_blobs
            if "." in blob.name and blob.name.rsplit(".", 1)[1].lower() in extensions
        ]

        return filtered_blobs
    except ResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Container not found")
    except AzureError as e:
        raise HTTPException(status_code=500, detail=f"Azure Blob Storage error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error listing blobs: {str(e)}")

def _download_blob(container_client, blob_name: str) -> Tuple[str, bytes]:
    """Download a blob from Azure Blob Storage."""
    try:
        blob_client = container_client.get_blob_client(blob_name)
        content = blob_client.download_blob().readall()
        return blob_name.split("/")[-1], content
    except ResourceNotFoundError:
        raise HTTPException(status_code=404, detail=f"Blob '{blob_name}' not found")
    except AzureError as e:
        raise HTTPException(status_code=500, detail=f"Azure Blob Storage error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error downloading blob: {str(e)}")

def retrieve_files_from_azure_blob(config) -> List[UploadFile]:
    """Retrieve files from Azure Blob Storage and return them as UploadFile objects."""
    try:
        container_client = _connect(config)
        blobs = _list_blobs(container_client, config.get("prefix", ""))

        files = []
        for blob in blobs:
            file_name, content = _download_blob(container_client, blob.name)
            file_like = io.BytesIO(content)
            files.append(UploadFile(filename=file_name, file=file_like))

        return files
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error retrieving files: {str(e)}")
