from setuptools import setup, find_packages

setup(
   name="presidio-milvus-vectorizer",
   author="Presidio",
   description="Private Python library to vectorize texts using milvus",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["pymilvus==2.5.9"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)