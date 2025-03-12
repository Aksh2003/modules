from setuptools import setup, find_packages

setup(
   name="file",
   author="Presidio",
   description="Private Python library to process all file types",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["PyPDF2==3.0.1", "pikepdf==9.5.2"],
   classifiers=[
       "Environment :: Web Environment",
       "Intended Audience :: Developers",
       "Operating System :: OS Independent",
       "Programming Language :: Python",
       "Programming Language :: Python :: 3.6",
       "Topic :: Internet :: WWW/HTTP",
       "Topic :: Internet :: WWW/HTTP :: Dynamic Content",
   ],
   python_requires='>=3.6',
   setup_requires=['setuptools-git-versioning'],
   version_config={
       "template": "{tag}",
       "dev_template": "{tag}.dev{ccount}+git.{sha}",
       "starting_version": "0.1.0"
   }
)
