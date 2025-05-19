from setuptools import setup, find_packages

setup(
   name="presidio-ollama-llm",
   author="Presidio",
   description="Private Python library to provide support for llms running locally through ollama.",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["langchain_ollama==0.3.3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)