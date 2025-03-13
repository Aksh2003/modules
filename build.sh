#!/bin/bash

for folder in */; do
    if [ -d "$folder" ]; then
        echo "Building $folder..."
        
        cd $folder
        rm -rf dist/
        python setup.py sdist bdist_wheel
        TWINE_PASSWORD=${CI_JOB_TOKEN} TWINE_USERNAME=gitlab-ci-token python -m twine upload --repository-url ${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/pypi dist/*
        cd ..

        echo "Published $folder package"
    fi
done