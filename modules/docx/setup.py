from setuptools import setup, find_packages

setup(
   name="presidio-docx",
   author="Presidio",
   description="Private Python library to process Doc file",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["python-docx==1.1.2"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)