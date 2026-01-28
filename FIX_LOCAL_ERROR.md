# Fix Local FastAPI/Pydantic Error

## Error
```
AttributeError: 'FieldInfo' object has no attribute 'in_'
```

This is a compatibility issue between FastAPI 0.104.1 and Pydantic 2.6+.

## Quick Fix

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
source venv/bin/activate
pip install --upgrade "fastapi>=0.115.0"
```

Then restart:
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## What Changed

- Updated `fastapi==0.104.1` to `fastapi>=0.115.0` in `requirements.txt`
- This version is compatible with Pydantic 2.6+

## Note

You can skip fixing this locally if you're deploying directly to `dev.datakru.com` - just make sure to update requirements.txt on the server.
