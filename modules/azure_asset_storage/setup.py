from setuptools import setup, find_packages

setup(
   name="presidio-azure-asset-storage",
   author="Presidio",
   description="Private Azure blob library to handle blob operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["azure-storage-blob>=12.0"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)
