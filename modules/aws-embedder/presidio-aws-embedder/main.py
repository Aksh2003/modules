"""
AWSEmbedder Module

Provides text embedding functionality using AWS bedrock.
"""

import boto3
import json

class AwsEmbedder:
    """
    Generates embeddings using AWS bedrock.
    """
    
    def __init__(self, config):
        """
        Initialize with AWS bedrock configuration.
        """
        self.config = config
        
        extra_kwargs = {}
        extra_kwargs["aws_access_key_id"] = config["AWS_ACCESS_KEY_ID"]
        extra_kwargs["aws_secret_access_key"] = config["AWS_SECRET_ACCESS_KEY"]
        extra_kwargs["aws_session_token"] = config["AWS_SESSION_TOKEN"]

        self.bedrock_client = boto3.client("bedrock-runtime", region_name=config["AWS_REGION"], **extra_kwargs)
        self.bedrock_model_id = config["BEDROCK_MODEL_ID"]

    def embed_text(self, text):
        """
        Generate embedding for input text.
        """
        payload = {"inputText": text}
        response = self.bedrock_client.invoke_model(
            body=json.dumps(payload),
            modelId=self.bedrock_model_id
        )
        response_body = json.loads(response["body"].read().decode("utf-8"))
        return response_body["embedding"]
    
    def embed_chunks(self, chunks):
        """
        Generate embeddings for a list of text chunks.
        """
        chunked_embeddings = []
        valid_chunks = []

        for chunk in chunks:
            if not chunk.strip(): 
                continue
            try:
                embedding = self.embed_text(chunk)
                if embedding:
                    chunked_embeddings.append(embedding)
                    valid_chunks.append(chunk)
            except Exception as e:
                print(f"Error embedding chunk: {e}")

        return valid_chunks, chunked_embeddings
