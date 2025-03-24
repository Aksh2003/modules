from setuptools import setup, find_packages

setup(
   name="presidio-opensearch",
   author="Presidio",
   description="Private Python library to get embeddings from OpenSearch",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["requests-aws4auth","opensearch-py","boto3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)