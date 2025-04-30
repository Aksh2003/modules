import boto3
from botocore.exceptions import ClientError

class AwsAssetStorage:
    """Service to handle chat history operations in PostgreSQL."""

    def __init__(self, config):
        """Initialize S3 connection."""
        self.s3_client = boto3.client('s3')
        self.bucket_name = config['bucket_name']
        print("S3 initialized successfully.")

    def upload_logo(self, client_id: str, light_theme_logo: bytes, dark_theme_logo: bytes):
        try:
            
            light_logo_key = f"clients/{client_id}/logos/light_logo.png"
            self.s3_client.put_object(
                        Bucket=self.bucket_name,
                        Key=light_logo_key,
                        Body=light_theme_logo,
                        ContentType='image/png'  
                    )
            light_logo_url = f"{self.bucket_name}#{light_logo_key}"

            dark_logo_key = f"clients/{client_id}/logos/dark_logo.png"
            self.s3_client.put_object(
                        Bucket=self.bucket_name,
                        Key=dark_logo_key,
                        Body=dark_theme_logo,
                        ContentType='image/png'  
                    )
            dark_logo_url = f"{self.bucket_name}#{dark_logo_key}"

            return light_logo_url, dark_logo_url
        except Exception as e:
            raise e
        
    def generate_access_url(self, logo_url: str):
        """
        Generate a presigned URL to access an S3 object.
        """
        try:
            bucket_name, object_key = logo_url.split("#", 1)
            response = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket_name, 'Key': object_key},
                ExpiresIn=86400 #24 hrs expiration time
            )
        except ClientError as e:
            raise Exception(f"Error generating presigned URL: {e}")
        
        return response
    def upload_files(self, file_key: str, file_content: bytes, content_type: str):
        """
        Upload a file (PDF, TXT, or any format) to S3.
        """
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=file_key,
                Body=file_content,
                ContentType=content_type
            )
            bucket_location = self.s3_client.get_bucket_location(Bucket=self.bucket_name)
            region = bucket_location.get('LocationConstraint')

            if region is None:
                region = 'us-east-1'

            file_url = f"https://{self.bucket_name}.s3.{region}.amazonaws.com/{file_key}"

            return file_url
        except Exception as e:
            raise Exception(f"Error uploading file to S3: {e}")
        
    

    