"""
Ollama LLM Model Module

Provides chat functionality using local LLMs running on Ollama.
"""
from langchain_ollama import ChatOllama

class LLMModel(ChatOllama):
    """
        Initializes the Chat Model with Ollama.
        
        :param config: A dictionary containing Ollama configuration.
    """
    def __init__(self, config: dict):
        super().__init__(
            base_url=config.get("base_url"),
            model=config.get("model"),
            temperature=config.get("temperature", 0),
            seed=config.get("seed", 1200)
        )