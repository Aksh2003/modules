from setuptools import setup, find_packages

setup(
   name="presidio-aws-asset-storage",
   author="Presidio",
   description="Private S3 library to handle S3 operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["boto3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)
