import unittest
from modules.aws_llm.presidio_aws_llm.main import LLMModel

class TestAWSLLMModel(unittest.TestCase):

    def test_initialization(self):
        config = {
            "model_id": "test_model_id",
            "model_region": "us-west-2"
        }
        model = LLMModel(config)
        self.assertEqual(model.model_id, "test_model_id")
        self.assertEqual(model.region_name, "us-west-2")

if __name__ == "__main__":
    unittest.main()
