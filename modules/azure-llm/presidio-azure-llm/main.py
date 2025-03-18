"""
Azure LLM Model Module

Provides chat functionality using Azure OpenAI.
"""

from langchain_openai import AzureChatOpenAI

class LLMModel(AzureChatOpenAI):

    def __init__(self, config: dict):
        """
        Initializes the Chat Model with Azure OpenAI.
        
        :param config: A dictionary containing Azure OpenAI configuration.
        """
        super().__init__(
            deployment_name=config.get("chat_model_deployment_name"),
            azure_endpoint=config.get("azure_openai_endpoint"),
            api_key=config.get("azure_openai_key"),
            openai_api_version=config.get("azure_openai_version"),
            temperature=config.get("temperature", 0),
            seed=config.get("seed", 1200),
            max_tokens=config.get("max_tokens", 4000),
        )