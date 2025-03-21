from setuptools import setup, find_packages

setup(
   name="presidio-aws-s3",
   author="Presidio",
   description="Retrive files from AWS S3 storage",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["boto3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)