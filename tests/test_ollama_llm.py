import unittest
from unittest.mock import patch, MagicMock
from modules.ollama_llm.presidio_ollama_llm.main import LLMModel

class TestOllamaLLMModel(unittest.TestCase):

    def test_initialization(self):
        config = {
            "model": "test_model",
            "base_url": "https://test.endpoint.com",
            "temperature": 0.5,
            "seed": 1300
        }
        model = LLMModel(config)
        self.assertEqual(model.model, "test_model")
        self.assertEqual(model.base_url, "https://test.endpoint.com")
        self.assertEqual(model.temperature, 0.5)
        self.assertEqual(model.seed, 1300)

    
    def test_initialization_with_defaults(self):
        config = {
            "model": "test_model",
            "base_url": "https://test.endpoint.com",
        }
        model = LLMModel(config)
        self.assertEqual(model.temperature, 0)
        self.assertEqual(model.seed, 1200)
    
    
    @patch('modules.ollama_llm.presidio_ollama_llm.main.ChatOllama.invoke')
    def test_invoke_method(self, mock_invoke):
        # Setup mock response
        mock_response = MagicMock()
        mock_response.content = "This is a test response"
        mock_invoke.return_value = mock_response
        
        # Initialize model
        config = {
            "model": "test_model",
            "base_url": "https://test.endpoint.com",
            "temperature": 0.5,
            "seed": 1300
        }
        model = LLMModel(config)
        
        # Test invoke method
        response = model.invoke("Tell me a joke")
        
        # Verify invoke was called with correct parameters
        mock_invoke.assert_called_once_with("Tell me a joke")
        self.assertEqual(response.content, "This is a test response")
    

    @patch('modules.ollama_llm.presidio_ollama_llm.main.ChatOllama.generate')
    def test_generate_method(self, mock_generate):
        # Setup mock response
        mock_response = MagicMock()
        mock_generate.return_value = mock_response
        
        # Initialize model
        config = {
            "model": "test_model",
            "base_url": "https://test.endpoint.com",
            "temperature": 0.5,
            "seed": 1300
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
