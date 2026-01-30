# ⚡ Testing Platform - Quick Start Guide

## 🎯 What You See Now

You're looking at the **Testing Platform** dashboard. It's empty because you haven't created any test suites yet.

---

## 🚀 Quick Start (5 Minutes)

### Step 1: Create Your First Test Suite

1. Click the **"+ New Test Suite"** button (top right, blue button)
2. Fill in:
   - **Name**: `My First Test Suite`
   - **Description**: `Testing data quality`
   - **Active**: ✅ (keep checked)
3. Click **"Create"**

### Step 2: Add Your First Test

After creating the suite, you'll see it in the list. Click on it, then:

1. Click **"Add Test"**
2. Fill in:
   - **Name**: `Check Data Exists`
   - **Description**: `Verify we have data`
   - **Test Type**: Select **"Row Count"**
   - **Severity**: `error`
   - **Enabled**: ✅

3. **Data Source**:
   - **Type**: `file` (easiest to start)
   - **Config**: 
     ```json
     {
       "file_path": "/path/to/your/data.csv"
     }
     ```
   - Or use **database**:
     ```json
     {
       "connection_string": "mysql+pymysql://user:pass@localhost/db",
       "table_name": "your_table"
     }
     ```

4. **Test Config** (for Row Count):
   ```json
   {
     "expected_count": 100,
     "tolerance": 10
   }
   ```
   This means: expect ~100 rows, allow ±10 difference

5. Click **"Create Test"**

### Step 3: Run Your Test

1. Click **"Run Test"** button next to your test
2. Wait a few seconds
3. View results in **"Latest Results"** section

---

## 📋 Common Test Types & Configs

### 1. Row Count Test
**Use**: Check if you have expected number of records

**Config**:
```json
{
  "expected_count": 1000,
  "tolerance": 50
}
```

### 2. Schema Validation
**Use**: Verify table structure matches expected

**Config**:
```json
{
  "expected_schema": {
    "columns": ["id", "name", "email"],
    "types": {
      "id": "integer",
      "name": "string",
      "email": "string"
    }
  },
  "tolerance": "strict"
}
```

### 3. Freshness Check
**Use**: Ensure data is up-to-date

**Config**:
```json
{
  "timestamp_column": "updated_at",
  "max_age_hours": 24
}
```

### 4. Completeness Check
**Use**: Ensure important columns aren't null

**Config**:
```json
{
  "columns": ["email", "phone"],
  "threshold": 0.95
}
```
(95% of records should have these fields)

### 5. Range Validation
**Use**: Check numeric values are in valid range

**Config**:
```json
{
  "column": "age",
  "min": 0,
  "max": 120
}
```

### 6. Format Validation (Regex)
**Use**: Validate email, phone, etc. formats

**Config**:
```json
{
  "column": "email",
  "pattern": "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$"
}
```

---

## 🔄 Typical Workflow

```
1. Create Test Suite
   ↓
2. Add Tests (one or more)
   ↓
3. Configure Data Source
   ↓
4. Set Test Parameters
   ↓
5. Run Tests
   ↓
6. View Results
   ↓
7. Fix Issues (if any)
   ↓
8. Schedule for Automation (optional)
```

---

## 💡 Example: Validate Customer Data

**Test Suite**: "Customer Data Quality"

**Test 1: Row Count**
- Expected: 10,000 customers
- Tolerance: 100

**Test 2: Email Format**
- Column: email
- Pattern: Email regex

**Test 3: Completeness**
- Columns: name, email, phone
- Threshold: 95%

**Test 4: Age Range**
- Column: age
- Min: 0, Max: 120

**Run all tests** → See which ones pass/fail → Fix data issues → Re-run

---

## 🎯 What Each Section Does

- **Test Suites**: Collections of related tests
- **Tests**: Individual data quality checks
- **Latest Results**: Most recent test execution results
- **Run Test**: Execute a single test
- **Run Suite**: Execute all tests in a suite

---

## ✅ Next Steps

1. **Create a test suite** (click "+ New Test Suite")
2. **Add a simple test** (start with Row Count)
3. **Run it** and see results
4. **Add more tests** as needed

**That's it!** You're ready to start testing your data quality! 🎉

---

For detailed information, see `TESTING_PLATFORM_WORKFLOW.md`
