from setuptools import setup, find_packages

setup(
   name="presidio-aisearch-vectorizer",
   author="Presidio",
   description="Private Python library to vectorize texts using azure as cloud provider",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["azure-search-documents==11.5.2", "azure-core==1.32.0"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)