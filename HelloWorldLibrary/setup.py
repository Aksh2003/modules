from setuptools import setup, find_packages

setup(
   name="new_library_package",
   author="An amazing developer",
   description="Private Python library who provides incredible features.",
   packages=find_packages(),
   include_package_data=True,
   # if any dependencies we want to install then
    #install_requires=["some library>=version"],
   classifiers=[
       "Environment :: Web Environment",
       "Intended Audience :: Developers",
       "Operating System :: OS Independent"
       "Programming Language :: Python",
       "Programming Language :: Python :: 3.6",
       "Topic :: Internet :: WWW/HTTP",
       "Topic :: Internet :: WWW/HTTP :: Dynamic Content"
   ],
   python_requires='>=3.6',
   setup_requires=['setuptools-git-versioning'],
   version_config={
       "dirty_template": "{tag}",
   }
)