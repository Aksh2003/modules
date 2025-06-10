import os
import json

class SecretStore:
    def __init__(self, base_path):
        """
        Initialize Local Secret Store.

        :param basepath: The basepath of the local store
        """
        self.base_path = base_path

    def store_secret(self, secret_name, secret_value):
        """Store a secret in a local JSON file."""
        file_name = f"{secret_name}.json"
        file_path = os.path.join(self.base_path, file_name)
        
        try:
            with open(file_path, 'w') as f:
                json.dump(secret_value, f)
            print(f"Secret '{secret_name}' stored successfully in '{file_path}'.")
            return True
        except Exception as e:
            print(f"Error storing secret '{secret_name}': {e}")
            return False

    def get_secret(self, secret_name):
        """Retrieve a secret from given base path and secret_name."""
        file_name = f"{secret_name}.json"
        file_path = os.path.join(self.base_path, file_name)

        # Check if the file exists
        if os.path.exists(file_path):
            # Open the JSON file and load its contents
            with open(file_path, 'r') as f:
                data = json.load(f)  
            return data
        else:
            print(f"File '{secret_name}' not found in '{self.base_path}'.")
            return None

    def update_secret(self, secret_name, new_value):
        """Update an existing secret in a local JSON file."""
        return self.store_secret(secret_name, new_value)

    def delete_secret(self, secret_name):
        """Delete a secret from a local JSON file."""
        file_name = f"{secret_name}.json"
        file_path = os.path.join(self.base_path, file_name)

        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"Secret '{secret_name}' deleted successfully from '{self.base_path}'.")
                return True
            except Exception as e:
                print(f"Error deleting secret '{secret_name}': {e}")
                return False
        else:
            print(f"File '{secret_name}' not found in '{self.base_path}'.")
            return False