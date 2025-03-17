import boto3
import json
from botocore.exceptions import BotoCoreError, ClientError

class AWSSecretManager:
    def __init__(self, region_name="us-east-1"):
        """Initialize AWS Secrets Manager client."""
        self.client = boto3.client("secretsmanager", region_name=region_name)

    def store_secret(self, secret_name, secret_value):
        """
        Store a secret in AWS Secrets Manager.

        :param secret_name: The name of the secret.
        :param secret_value: A dictionary containing the secret data.
        :return: Response from AWS.
        """
        try:
            response = self.client.create_secret(
                Name=secret_name,
                SecretString=json.dumps(secret_value),
            )
            return response
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceExistsException":
                return self.update_secret(secret_name, secret_value)
            print(f"Error storing secret: {e}")
            return None

    def update_secret(self, secret_name, secret_value):
        """
        Update an existing secret.

        :param secret_name: The name of the secret.
        :param secret_value: A dictionary containing the secret data.
        :return: Response from AWS.
        """
        try:
            response = self.client.update_secret(
                SecretId=secret_name,
                SecretString=json.dumps(secret_value),
            )
            return response
        except BotoCoreError as e:
            print(f"Error updating secret: {e}")
            return None

    def get_secret(self, secret_name):
        """
        Retrieve a secret from AWS Secrets Manager.

        :param secret_name: The name of the secret.
        :return: The secret value as a dictionary.
        """
        try:
            response = self.client.get_secret_value(SecretId=secret_name)
            return json.loads(response["SecretString"])
        except BotoCoreError as e:
            print(f"Error retrieving secret: {e}")
            return None

    def delete_secret(self, secret_name, force_delete=False):
        """
        Delete a secret from AWS Secrets Manager.

        :param secret_name: The name of the secret.
        :param force_delete: If True, deletes immediately. Otherwise, sets a recovery window.
        :return: Response from AWS.
        """
        try:
            response = self.client.delete_secret(
                SecretId=secret_name,
                ForceDeleteWithoutRecovery=force_delete
            )
            return response
        except BotoCoreError as e:
            print(f"Error deleting secret: {e}")
            return None