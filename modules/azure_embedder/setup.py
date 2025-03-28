from setuptools import setup, find_packages

setup(
   name="presidio-azure-embedder",
   author="Presidio",
   description="Private Python library to embed texts using azure as cloud provider",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["langchain_openai==0.2.10"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)