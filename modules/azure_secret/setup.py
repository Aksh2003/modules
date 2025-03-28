from setuptools import setup, find_packages

setup(
   name="presidio-azure-secret",
   author="Presidio",
   description="Store and retrieve secrets from Azure Key Vault",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["azure-identity",
        "azure-keyvault-secrets"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)