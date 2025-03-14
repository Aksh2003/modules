from setuptools import setup, find_packages

setup(
   name="presidio-aws-embedder",
   author="Presidio",
   description="Private Python library to embed texts using aws as cloud provider",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["boto3==1.37.12"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)