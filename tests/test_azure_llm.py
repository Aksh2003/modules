import unittest
from unittest.mock import patch, MagicMock
from modules.azure_llm.presidio_azure_llm.main import LLMModel

class TestAzureLLMModel(unittest.TestCase):

    def test_initialization(self):
        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "v1",
            "temperature": 0.5,
            "seed": 1234,
            "max_tokens": 1000
        }
        model = LLMModel(config)
        self.assertEqual(model.deployment_name, "test_deployment")
        self.assertEqual(model.azure_endpoint, "https://test.endpoint.com")
        self.assertIsNotNone(model.client)  # Check if the client is initialized
        self.assertEqual(model.openai_api_version, "v1")
        self.assertEqual(model.temperature, 0.5)
        self.assertEqual(model.seed, 1234)
        self.assertEqual(model.max_tokens, 1000)
    
    def test_initialization_with_defaults(self):
        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "v1"
        }
        model = LLMModel(config)
        self.assertEqual(model.temperature, 0)
        self.assertEqual(model.seed, 1200)
        self.assertEqual(model.max_tokens, 4000)
    
    @patch('modules.azure_llm.presidio_azure_llm.main.AzureChatOpenAI.invoke')
    def test_invoke_method(self, mock_invoke):
        # Setup mock response
        mock_response = MagicMock()
        mock_response.content = "This is a test response"
        mock_invoke.return_value = mock_response
        
        # Initialize model
        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "v1"
        }
        model = LLMModel(config)
        
        # Test invoke method
        response = model.invoke("Tell me a joke")
        
        # Verify invoke was called with correct parameters
        mock_invoke.assert_called_once_with("Tell me a joke")
        self.assertEqual(response.content, "This is a test response")
    
    @patch('modules.azure_llm.presidio_azure_llm.main.AzureChatOpenAI.generate')
    def test_generate_method(self, mock_generate):
        # Setup mock response
        mock_response = MagicMock()
        mock_generate.return_value = mock_response
        
        # Initialize model
        config = {
            "deployment_name": "test_deployment",
            "endpoint": "https://test.endpoint.com",
            "key": "test_key",
            "api_version": "v1"
        }
        model = LLMModel(config)
        
        # Test generate method with multiple prompts
        prompts = ["What is AI?", "How does machine learning work?"]
        response = model.generate(prompts)
        
        # Verify generate was called with correct parameters
        mock_generate.assert_called_once_with(prompts)
        self.assertEqual(response, mock_response)

if __name__ == "__main__":
    unittest.main()
