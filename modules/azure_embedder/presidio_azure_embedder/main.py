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
            azure_deployment=config["deployment_name"],
            azure_endpoint=config["endpoint"],
            api_key=config["key"],
            openai_api_version=config["api_version"],
            dimensions=1536
        )

    def embed_text(self, text):
        """
        Generate embedding for input text.
        """
        return self.model.embed_query(text)
    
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