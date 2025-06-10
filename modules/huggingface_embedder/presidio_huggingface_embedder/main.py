""" 
Hugging Face Embeddings Module
Provides text embedding functionality using Hugging Face models.
"""
from langchain_huggingface import HuggingFaceEmbeddings

class HuggingfaceEmbedder:
    """
    Initializes the Embeddings Model with Hugging Face.
    
    :param config: A dictionary containing Hugging Face configuration.
    """
    def __init__(self, config: dict):
        if config.get("encode_kwargs", None) is None:
            config["encode_kwargs"] = {"normalize_embeddings": True}

        self._model = HuggingFaceEmbeddings(
            model_name=config.get("model_name", "BAAI/bge-base-en-v1.5"),
            model_kwargs=config.get("model_kwargs", {"device": "cpu"}),
            encode_kwargs=config.get("encode_kwargs")
        )

    def embed_text(self, text):
        """
        Generate embedding for input text.
        """
        return self._model.embed_query(text)
    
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