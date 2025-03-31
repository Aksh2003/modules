from setuptools import setup, find_packages

setup(
   name="presidio-dynamo",
   author="Presidio",
   description="Private Python library to handle DynamoDB operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["pydantic==2.10.2","passlib==1.7.4"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)
