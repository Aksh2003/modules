""" 
Hugging Face Embeddings Module
Provides text embedding functionality using Hugging Face models.
"""
from langchain_huggingface import HuggingFaceEmbeddings

class HuggingfaceEmbedder(HuggingFaceEmbeddings):
    """
    Initializes the Embeddings Model with Hugging Face.
    
    :param config: A dictionary containing Hugging Face configuration.
    """
    def __init__(self, config: dict):
        super().__init__(
            model_name=config.get("model_name", "BAAI/bge-base-en-v1.5"),
            model_kwargs=config.get("model_kwargs", {"device": "cpu"}),
            encode_kwargs=config.get("encode_kwargs", {"normalize_embeddings": True})
        )