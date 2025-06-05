"""
AWS LLM Model Module

Provides chat functionality using AWS Bedrock.
"""

from langchain_aws.chat_models import ChatBedrock

class LLMModel(ChatBedrock):

    def __init__(self, config: dict):
        """
        Initializes the Chat Model with AWS bedrock configuration.

        :param config: A dictionary containing configuration values for AWS ChatModel
        """

        model_kwargs = {
            "temperature": config.get("temperature", 0),
        }

        super().__init__(
            model_id=config.get("model_id"),
            region_name=config.get("model_region"),
            model_kwargs=model_kwargs
        )