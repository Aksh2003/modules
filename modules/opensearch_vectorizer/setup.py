from setuptools import setup, find_packages

setup(
   name="presidio-opensearch-vectorizer",
   author="Presidio",
   description="Private Python library to embed texts using aws as cloud provider",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["opensearch-py==2.8.0", "requests==2.32.3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)