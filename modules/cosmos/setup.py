from setuptools import setup, find_packages

setup(
   name="presidio-cosmos",
   author="Presidio",
   description="Private Python library to handle CosmosDB operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["azure-cosmos==4.9.0", "pydantic==2.10.2"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)
