import importlib.util
import subprocess
import sys

class GitlabModuleDetails():
    package_name: str
    gitlab_url: str
    project_id: str
    access_token: str

    def __init__(self, 
                package_name: str,
                gitlab_url: str,
                project_id: str,
                access_token: str):
        self.package_name = package_name
        self.gitlab_url = gitlab_url
        self.project_id = project_id
        self.access_token = access_token

def install_and_import_from_gitlab(module_details: GitlabModuleDetails):
    """
    Checks if a module is installed. If not, it attempts to install it using pip.
    Then, it imports the module and returns it.

    Args:
        module_name: The name of the module to install and import (string).

    Returns:
        The imported module if successful, None otherwise.  Prints messages
        indicating success or failure.
    """
    package_name = module_details.package_name
    import_name = package_name.replace('-', '_')
    try:
        spec = importlib.util.find_spec(import_name)
        if spec is None:
            raise ModuleNotFoundError

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        print(f"Module '{package_name}' already installed.")
        return module

    except ModuleNotFoundError:
        print(f"Module '{package_name}' not found. Attempting to install...")
        try:
            access_token = module_details.access_token
            gitlab_url = module_details.gitlab_url
            project_id = module_details.project_id
            full_url = f"https://__token__:{access_token}@{gitlab_url}/api/v4/projects/{project_id}/packages/pypi/simple"
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", f"--index-url={full_url}", package_name],
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL,
            )
            print(f"Module '{package_name}' installed successfully.")

            spec = importlib.util.find_spec(import_name)
            if spec is None:
                print(f"Error: '{package_name}' installed but could not be imported.")
                return None

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        except subprocess.CalledProcessError as e:
            print(f"Error installing '{package_name}': {e}")
            return None

def call_function_from_gitlab_module(file: bytes, file_type: str, gitlab_url: str, project_id: str, access_token: str):
    """
    Installs and calls a function from a GitLab-hosted module that does not define a class.
    """
    file_package_name = f'presidio-{file_type}'
    module_details = GitlabModuleDetails(file_package_name, gitlab_url, project_id, access_token)
    file_module = install_and_import_from_gitlab(module_details)

    if file_module is None:
        raise ImportError(f"Failed to load module '{file_package_name}'")

    func = getattr(file_module, 'retrieve_texts', None)
    return func(file)