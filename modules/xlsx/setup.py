from setuptools import setup, find_packages

setup(
   name="presidio-xlsx",
   author="Presidio",
   description="Private Python library to process xlsx file",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["openpyxl==3.1.5"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)