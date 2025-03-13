from setuptools import setup, find_packages

setup(
   name="presidio-csv",
   author="Presidio",
   description="Private Python library to process csv file",
   packages=find_packages(),
   include_package_data=True,
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)