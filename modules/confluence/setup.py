from setuptools import setup, find_packages

setup(
   name="presidio-confluence",
   author="Presidio",
   description="Private Python library to fetch text from Confluence",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["atlassian-python-api==3.33.0", "aiohttp"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)