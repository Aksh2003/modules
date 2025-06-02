from setuptools import setup, find_packages

setup(
    name="presidio-huggingface-embedder",
    author="Presidio",
    description="Private Python library to provide support for embeddings using Hugging Face models.",
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        "langchain-huggingface==0.2.0",
        "sentence-transformers==4.1.0"
    ],
    classifiers=[],
    python_requires='>=3.0',
    use_scm_version=True,
    setup_requires=['setuptools_scm'],
)