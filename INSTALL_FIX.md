# Fix for Python 3.13 Compatibility

## Issue
Pandas 2.1.3 doesn't support Python 3.13 (compilation errors). 

## Solution
Updated `requirements.txt` to use newer pandas version that supports Python 3.13.

## Install Steps

```bash
# Make sure you're in the venv
source venv/bin/activate

# Install updated requirements
pip install --upgrade pip
pip install pandas>=2.2.0 numpy>=1.26.0
pip install -r requirements.txt
```

Or install everything fresh:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

The updated requirements.txt now uses:
- `pandas>=2.2.0` (instead of 2.1.3) - supports Python 3.13
- `numpy>=1.26.0,<2.0.0` (more flexible version)

After installation succeeds, run:
```bash
python migrations/create_testing_tables.py
```
