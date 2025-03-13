from setuptools import setup, find_packages

setup(
   name="file",
   author="Presidio",
   description="Private Python library to process all file types",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["PyPDF2==3.0.1", "pikepdf==9.5.2"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)