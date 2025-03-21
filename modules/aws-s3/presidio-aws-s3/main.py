from typing import Any, Dict, List, Optional, Tuple
from aiohttp import ClientError
import boto3
from botocore.exceptions import NoCredentialsError, BotoCoreError, ClientError
from fastapi import UploadFile, HTTPException
import io

def _connect(config):
    """Establish a connection to AWS S3."""
    try:
        if isinstance(config, dict):
            session = boto3.Session()
            credentials = session.get_credentials()

            if credentials is None:
                return boto3.client(
                    "s3",
                    aws_access_key_id=config.get("access_key_id", ""),
                    aws_secret_access_key=config.get("secret_access_key", ""),
                    aws_session_token=config.get("session_token", ""),
                )
            else:
                return boto3.client(
                    "s3",
                    aws_access_key_id=credentials.access_key,
                    aws_secret_access_key=credentials.secret_key,
                    aws_session_token=credentials.token,
                )
    except NoCredentialsError:
        raise HTTPException(status_code=401, detail="AWS credentials not found")
    except BotoCoreError as e:
        raise HTTPException(status_code=500, detail=f"Error initializing S3 client: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

def _list_objects(s3_client, bucket_name: str, prefix: Optional[str] = None, extensions: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Lists allowed objects in the S3 bucket."""
    if extensions is None:
        extensions = {"pdf", "docx", "xlsx", "zip", "txt", "csv", "log"}

    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        page_iterator = paginator.paginate(Bucket=bucket_name, Prefix=prefix or "")

        filtered_objects = []
        for page in page_iterator:
            if "Contents" not in page:
                continue

            for obj in page["Contents"]:
                key = obj["Key"]
                file_name = key.split("/")[-1]

                if file_name and "." in file_name and file_name.rsplit(".", 1)[1].lower() in extensions:
                    filtered_objects.append(obj)

        return filtered_objects
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code == "NoSuchBucket":
            raise HTTPException(status_code=404, detail=f"Bucket '{bucket_name}' not found")
        elif error_code == "403":
            raise HTTPException(status_code=403, detail="Access denied to S3 bucket")
        else:
            raise HTTPException(status_code=500, detail=f"S3 client error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error listing objects: {str(e)}")

def _download_object(s3_client, bucket_name: str, object_key: str) -> Tuple[str, bytes]:
    """Download an object from the S3 bucket."""
    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=object_key)
        content = response["Body"].read()
        file_name = object_key.split("/")[-1]

        return file_name, content
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code == "NoSuchKey":
            raise HTTPException(status_code=404, detail=f"Object '{object_key}' not found")
        elif error_code == "NoSuchBucket":
            raise HTTPException(status_code=404, detail=f"Bucket '{bucket_name}' not found")
        else:
            raise HTTPException(status_code=500, detail=f"Error downloading S3 object: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error downloading object: {str(e)}")

def retrieve_files(config) -> List[UploadFile]:
    """Retrieve files from AWS S3."""
    try:
        s3_client = _connect(config)
        if isinstance(config, dict):
            objects = _list_objects(s3_client, config.get("bucket_name", ""), config.get("prefix", ""))
        files = []

        for obj in objects:
            file_name, content = _download_object(s3_client, config.get("bucket_name"), obj["Key"])
            file_like = io.BytesIO(content)
            upload_file = UploadFile(filename=file_name, file=file_like)
            files.append(upload_file)

        return files
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")
