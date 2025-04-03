from setuptools import setup, find_packages

setup(
   name="presidio-sharepoint",
   author="Presidio",
   description="Private Python library to fetch text from Sharepoint",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["requests>=2.25.1", "beautifulsoup4>=4.9.3"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)