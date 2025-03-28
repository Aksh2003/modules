from setuptools import setup, find_packages

setup(
   name="presidio-aws-llm",
   author="Presidio",
   description="Private Python library to initialize and embed texts using aws as cloud provider.",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["langchain-aws==0.2.12"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)