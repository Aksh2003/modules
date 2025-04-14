## Publish from Locally

### 1. Create a Virtual Environment:

```
python3 -m venv .venv
source ./.venv/bin/activate
```

### 2. Install Requirements:

```
pip3 install -r requirements.txt
```

### 3. Goto any modules dir

```
cd modules/csv
```

### 4. Set the Package Version Number:

```
export SETUPTOOLS_SCM_PRETEND_VERSION=<VERSION_NUMBER>
Example: export SETUPTOOLS_SCM_PRETEND_VERSION=0.0.1
```

### 4. Build the Package Locally:

```
python3 setup.py sdist bdist_wheel
```

### 5. Publish Package from Local:
```
TWINE_PASSWORD=<PERSONAL_ACCESS_TOKEN> TWINE_USERNAME=gitlab-ci-token python -m twine upload --repository-url https://gitlab.presidio.com/api/v4/projects/<PROJECT_ID>/packages/pypi dist/*
```
	
	
	

## Publish from GitLab

### 1. Deploy & Publish Package:
```
git tag 0.0.1 -m "Release My new package"
git push origin 0.0.1
```