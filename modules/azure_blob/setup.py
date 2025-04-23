from setuptools import setup, find_packages

setup(
   name="presidio-azure-blob",
   author="Presidio",
   description="Retrive files from azure blob storage",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["azure-identity", "azure-storage-blob"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)