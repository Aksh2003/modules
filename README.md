## Setup Instructions for Modules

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
cd file
```

### 4. Build the Package:

```
python3 setup.py sdist bdist_wheel
```