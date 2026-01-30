# Fix: Missing email-validator Package

## Issue
The application fails to start with error:
```
ImportError: email-validator is not installed, run `pip install 'pydantic[email]'`
```

## Solution

### Step 1: Install the missing package

Run this command in your terminal:

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
source venv/bin/activate
pip install email-validator
```

**OR** install with Pydantic's email extras:

```bash
pip install 'pydantic[email]'
```

### Step 2: Verify installation

```bash
pip list | grep email-validator
```

You should see `email-validator` in the list.

### Step 3: Restart the application

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## What was changed

- ✅ Added `email-validator>=2.0.0` to `requirements.txt`
- ⚠️ You need to run `pip install email-validator` manually (SSL issue in sandbox)

## Why this happened

Pydantic's `EmailStr` type requires the `email-validator` package for email validation. This is an optional dependency that needs to be installed separately.
