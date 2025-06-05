from setuptools import setup, find_packages

setup(
   name="presidio-local-asset-storage",
   author="Presidio",
   description="Private Local Storage library to handle blob operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=[],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)