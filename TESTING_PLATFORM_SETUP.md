# Testing Platform - Setup & Run Guide

## ✅ Verification Complete

All components of the Testing Platform have been successfully created and integrated:

- ✅ **Database Models** (`app/models/testing.py`) - TestSuite, Test, TestResult, TestExecution, TestSchedule
- ✅ **Pydantic Schemas** (`app/schemas/testing.py`) - All request/response schemas
- ✅ **Test Validators** (`app/services/test_validator.py`) - 9 test types implemented
- ✅ **Test Executor** (`app/services/test_executor.py`) - Data loading and test execution
- ✅ **API Router** (`app/routers/testing.py`) - All REST endpoints
- ✅ **Web UI** (`templates/tools/testing.html`) - User interface
- ✅ **Router Integration** - Included in `app/main.py` and `app/routers/web_pages.py`
- ✅ **Navigation** - Added to `templates/tools/base.html`
- ✅ **User Model** - Relationships added to `app/models/user.py`

---

## 🚀 How to Run the Testing Platform

### Step 1: Activate Virtual Environment

```bash
cd dataengineeringapp
source venv/bin/activate  # On macOS/Linux
# OR
venv\Scripts\activate  # On Windows
```

### Step 2: Install Dependencies (if not already installed)

```bash
pip install -r requirements.txt
```

### Step 3: Run Database Migration

Create the testing platform tables:

```bash
python migrations/create_testing_tables.py
```

**Expected Output:**
```
🔄 Creating testing platform tables...
✅ Successfully created testing platform tables!

Created tables:
  - test_suites
  - tests
  - test_results
  - test_executions
  - test_schedules

✨ Migration complete!
```

### Step 4: Start the Application

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**OR** if you have a systemd service:

```bash
sudo systemctl start dataengineeringapp
sudo systemctl status dataengineeringapp
```

### Step 5: Access the Testing Platform

1. **Open your browser** and navigate to:
   ```
   http://localhost:8000/tools/testing
   ```
   (Or your server's IP/domain if deployed)

2. **Login** if not already authenticated (you'll be redirected to `/auth/login`)

3. **Start using the platform:**
   - Create a Test Suite
   - Add Tests to the suite
   - Configure data sources (file, database, or API)
   - Run tests and view results

---

## 📋 Quick Test Checklist

### Verify Database Tables

```bash
# If using SQLite
sqlite3 dataengineering_app.db ".tables" | grep test

# If using PostgreSQL
psql $DATABASE_URL -c "\dt" | grep test
```

You should see:
- `test_suites`
- `tests`
- `test_results`
- `test_executions`
- `test_schedules`

### Verify API Endpoints

```bash
# Health check
curl http://localhost:8000/health

# List test suites (requires authentication)
curl -X GET http://localhost:8000/api/testing/suites \
  -H "Cookie: session_token=YOUR_SESSION_TOKEN"
```

### Verify UI Access

1. Navigate to `http://localhost:8000/tools/testing`
2. You should see the Testing Platform interface
3. Check browser console for any JavaScript errors

---

## 🧪 Example: Create Your First Test

### 1. Create a Test Suite

Via UI:
- Click "Create New Test Suite"
- Enter name: "My First Suite"
- Enter description: "Testing data quality"
- Click "Create"

Via API:
```bash
curl -X POST http://localhost:8000/api/testing/suites \
  -H "Content-Type: application/json" \
  -H "Cookie: session_token=YOUR_SESSION_TOKEN" \
  -d '{
    "name": "My First Suite",
    "description": "Testing data quality",
    "is_active": true
  }'
```

### 2. Add a Test

Via UI:
- Select your test suite
- Click "Add Test"
- Choose test type (e.g., "Row Count")
- Configure:
  - **Name**: "Check customer count"
  - **Data Source**: File
  - **File Path**: `/path/to/your/data.csv`
  - **Expected Count**: 1000
  - **Tolerance**: 10
- Click "Create Test"

### 3. Run the Test

Via UI:
- Click "Run Test" next to your test
- View results in the "Latest Results" section

Via API:
```bash
curl -X POST http://localhost:8000/api/testing/executions \
  -H "Content-Type: application/json" \
  -H "Cookie: session_token=YOUR_SESSION_TOKEN" \
  -d '{
    "test_ids": [1],
    "suite_id": null
  }'
```

---

## 🔧 Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'app.models.testing'"

**Solution:**
```bash
# Make sure you're in the dataengineeringapp directory
cd dataengineeringapp

# Verify the file exists
ls -la app/models/testing.py

# Reinstall dependencies
pip install -r requirements.txt
```

### Issue: "Table 'test_suites' already exists"

**Solution:**
This is normal if you've run the migration before. The script uses `Base.metadata.create_all()` which won't recreate existing tables. If you need to reset:

```python
# Use SQLAlchemy to drop and recreate (be careful - this deletes data!)
from app.database import engine, Base
from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule

Base.metadata.drop_all(bind=engine, tables=[TestSuite.__table__, Test.__table__, TestResult.__table__, TestExecution.__table__, TestSchedule.__table__])
Base.metadata.create_all(bind=engine)
```

### Issue: "Authentication required" error

**Solution:**
1. Make sure you're logged in via the web UI first
2. Get your session token from browser cookies
3. Include it in API requests: `Cookie: session_token=YOUR_TOKEN`

### Issue: "File not found" when loading data

**Solution:**
- Use absolute paths for file data sources
- Ensure the file exists and is readable
- Check file permissions

### Issue: Database connection errors

**Solution:**
1. Check your `.env` file has `DATABASE_URL` set correctly
2. Verify database is running
3. Test connection:
   ```python
   from app.database import engine
   engine.connect()
   ```

---

## 📚 Available Test Types

The platform supports 9 test types:

1. **Schema Validation** - Verify column names and types
2. **Freshness** - Check data is up-to-date
3. **Row Count** - Validate expected number of rows
4. **Duplicates** - Detect duplicate records
5. **Completeness** - Check for missing/null values
6. **Uniqueness** - Verify unique constraints
7. **Range** - Validate numeric ranges
8. **Format** - Check string patterns (regex)
9. **Custom SQL** - Run custom SQL assertions

---

## 🎯 Next Steps

1. **Create test suites** for your data pipelines
2. **Add tests** for critical data quality checks
3. **Schedule tests** to run automatically
4. **Monitor results** via the dashboard
5. **Set up alerts** for failed tests (future enhancement)

---

## 📖 Additional Resources

- **API Documentation**: Visit `http://localhost:8000/docs` for interactive API docs
- **Test Validator Details**: See `app/services/test_validator.py` for validation logic
- **Test Executor Details**: See `app/services/test_executor.py` for execution logic

---

## ✨ You're All Set!

The Testing Platform is ready to use. Start by creating a test suite and adding your first test!
