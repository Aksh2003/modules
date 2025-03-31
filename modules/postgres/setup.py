from setuptools import setup, find_packages

setup(
   name="presidio-postgres",
   author="Presidio",
   description="Private Python library to handle PostgresDB operations",
   packages=find_packages(),
   include_package_data=True,
   install_requires=["sqlalchemy==2.0.38", "psycopg2-binary==2.9.10", "pydantic==2.10.2","passlib==1.7.4"],
   classifiers=[],
   python_requires='>=3.0',
   use_scm_version=True,
   setup_requires=['setuptools_scm'],
)
