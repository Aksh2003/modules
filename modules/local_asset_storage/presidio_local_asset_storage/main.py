from pathlib import Path
import os

class LocalAssetStorage:
    """Service to handle client asset storage in Local Storage."""
    def __init__(self, config: dict):
        self.base_path = Path(config.get('base_path'))
        self.base_path.mkdir(parents=True, exist_ok=True)
        
    def __create_client_logo_folder(self, client_id: str):
        client_logo_folder_path = self.base_path.joinpath("clients", client_id, "logos")
        client_logo_folder_path.mkdir(parents=True, exist_ok=True)
        return client_logo_folder_path

    def upload_logo(self, client_id: str, light_theme_logo: bytes, dark_theme_logo: bytes):
        """Upload light and dark theme logos."""
        try:
            client_logo_folder_path = self.__create_client_logo_folder(client_id)
            light_logo_path = client_logo_folder_path.joinpath("light_logo.png")
            with light_logo_path.open('wb') as f:
                f.write(light_theme_logo)

            dark_logo_path = client_logo_folder_path.joinpath("dark_logo.png")
            with dark_logo_path.open('wb') as f:
                f.write(dark_theme_logo)

            return light_logo_path.as_posix(), dark_logo_path.as_posix()
        except Exception as e:
            raise e
        
    def generate_access_url(self, file_path: str):
        """Gwt file uri."""
        return Path(file_path).as_posix()
    
    def upload_files(self, file_key: str, file_content: bytes, content_type: str):
        """Upload a generic file to Local Storage."""
        try:
            file_path = self.base_path.joinpath(file_key)

            # Create directory if it doesn't exist
            os.makedirs(file_path.parent, exist_ok=True)

            with file_path.open('wb') as f:
                f.write(file_content)

            return file_path.as_posix()
        except Exception as e:
            raise Exception(f"Error uploading file to Local Storage: {str(e)}")