from setuptools import setup, find_packages

setup(
   name="presidio-public-url",
   author="Presidio",
   description="Private Python library to retreive data from public url",
   packages=find_packages(),
   include_package_data=True,
   classifiers=[],
   install_requires=["aiohttp>=3.8.0",
"beautifulsoup4>=4.10.0",
"asyncio>=3.4.3"],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)