from setuptools import setup, find_packages

setup(
   name="presidio-pinecone-vectorizer",
   author="Presidio",
   description="Private Python library to store vectors using Pinecone as vector database",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["pinecone"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm']
) 