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

        # Only add credentials if they are explicitly provided
        if "key_id" in config and "secret_access_key" in config:
            extra_kwargs["aws_access_key_id"] = config["key_id"]
            extra_kwargs["aws_secret_access_key"] = config["secret_access_key"]
            if "session_token" in config:
                extra_kwargs["aws_session_token"] = config["session_token"]

        self.bedrock_client = boto3.client("bedrock-runtime", region_name=config["model_region"], **extra_kwargs)
        self.bedrock_model_id = config["model_id"]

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
        Generate embeddings for a list of text chunks while preserving metadata.
        """
        chunked_embeddings = []
        valid_chunks = []

        for chunk in chunks:
            text = chunk.page_content
            metadata = chunk.metadata  # Preserve metadata

            if not text.strip(): 
                continue

            try:
                embedding = self.embed_text(text)
                if embedding:
                    chunked_embeddings.append(embedding)
                    valid_chunks.append({"text": text, "metadata": metadata})  # Store text with metadata
            except Exception as e:
                print(f"Error embedding chunk: {e}")

        return valid_chunks, chunked_embeddings