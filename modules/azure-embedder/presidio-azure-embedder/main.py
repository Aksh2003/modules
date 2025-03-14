"""
AzureEmbedder Module

Provides text embedding functionality using Azure OpenAI.
"""

from langchain_openai import AzureOpenAIEmbeddings

class AzureEmbedder:
    """
    Generates embeddings using Azure OpenAI.
    """
    
    def __init__(self, config):
        """
        Initialize with Azure OpenAI configuration.
        """
        self.config = config
        self.model = AzureOpenAIEmbeddings(
            azure_deployment=config["MODEL_DEPLOYMENT_NAME"],
            azure_endpoint=config["AZURE_OPENAI_ENDPOINT"],
            api_key=config["AZURE_OPENAI_KEY"],
            openai_api_version="2024-02-01",
            dimensions=1536
        )

    def embed_text(self, text):
        """
        Generate embedding for input text.
        """
        return self.model.embed_query(text)
    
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
