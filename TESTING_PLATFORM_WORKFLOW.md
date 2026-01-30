# 🧪 Testing Platform - Complete Workflow Guide

## 🎯 What is the Testing Platform?

The Testing Platform allows you to create, manage, and execute **data quality tests** for your ETL pipelines. It helps ensure your data is accurate, complete, and meets your quality standards.

---

## 📋 Complete Workflow

### Step 1: Create a Test Suite

A **Test Suite** is a collection of related tests that you run together.

1. Click **"+ New Test Suite"** button (top right)
2. Fill in the form:
   - **Name**: e.g., "Customer Data Quality Checks"
   - **Description**: e.g., "Validates customer data completeness and accuracy"
   - **Active**: Keep checked (enabled)
3. Click **"Create"**

**Example:**
- Name: `Daily Sales Data Validation`
- Description: `Validates sales data freshness, completeness, and schema`

---

### Step 2: Add Tests to Your Suite

After creating a suite, you'll see it in the list. Click on it to add tests.

#### Available Test Types:

1. **Schema Validation** - Check column names and data types match expected structure
2. **Freshness** - Verify data is up-to-date (e.g., updated within last 24 hours)
3. **Row Count** - Validate expected number of rows (e.g., should have ~1000 rows)
4. **Duplicates** - Detect duplicate records
5. **Completeness** - Check for missing/null values in specific columns
6. **Uniqueness** - Verify unique constraints (e.g., email addresses are unique)
7. **Range** - Validate numeric ranges (e.g., age between 0-120)
8. **Format** - Check string patterns using regex (e.g., email format, phone number)
9. **Custom SQL** - Run custom SQL assertions

#### How to Add a Test:

1. Click **"Add Test"** in your test suite
2. Fill in test details:
   - **Name**: e.g., "Check customer count"
   - **Description**: What this test validates
   - **Test Type**: Select from dropdown (e.g., "Row Count")
   - **Severity**: error, warning, or info
   - **Enabled**: Keep checked

3. **Configure Data Source:**
   - **Data Source Type**: Choose one:
     - **File**: Upload CSV/Excel file
     - **Database**: Connect to MySQL/PostgreSQL
     - **API**: Fetch data from REST API

   - **Data Source Config**: 
     - **File**: `{"file_path": "/path/to/data.csv"}`
     - **Database**: 
       ```json
       {
         "connection_string": "mysql+pymysql://user:pass@host/db",
         "table_name": "customers",
         "query": "SELECT * FROM customers"
       }
       ```
     - **API**: 
       ```json
       {
         "url": "https://api.example.com/data",
         "method": "GET",
         "headers": {"Authorization": "Bearer token"}
       }
       ```

4. **Configure Test Parameters** (depends on test type):

   **For Row Count:**
   ```json
   {
     "expected_count": 1000,
     "tolerance": 10
   }
   ```

   **For Schema Validation:**
   ```json
   {
     "expected_schema": {
       "columns": ["id", "name", "email", "age"],
       "types": {
         "id": "integer",
         "name": "string",
         "email": "string",
         "age": "integer"
       }
     },
     "tolerance": "strict"
   }
   ```

   **For Freshness:**
   ```json
   {
     "timestamp_column": "updated_at",
     "max_age_hours": 24
   }
   ```

   **For Completeness:**
   ```json
   {
     "columns": ["email", "phone"],
     "threshold": 0.95
   }
   ```

   **For Range:**
   ```json
   {
     "column": "age",
     "min": 0,
     "max": 120
   }
   ```

   **For Format (Regex):**
   ```json
   {
     "column": "email",
     "pattern": "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$"
   }
   ```

   **For Custom SQL:**
   ```json
   {
     "sql": "SELECT COUNT(*) FROM customers WHERE age < 0 OR age > 120",
     "expected_result": 0
   }
   ```

5. Click **"Create Test"**

---

### Step 3: Run Tests

#### Option A: Run Single Test
- Click **"Run Test"** button next to a specific test
- View results immediately

#### Option B: Run All Tests in Suite
- Click **"Run Suite"** button
- All tests in the suite will execute
- View summary of results

#### Option C: Run Specific Tests
- Select multiple tests using checkboxes
- Click **"Run Selected Tests"**

---

### Step 4: View Results

After running tests, you'll see:

1. **Test Status**:
   - ✅ **Passed** - Test met all criteria
   - ❌ **Failed** - Test did not meet criteria
   - ⚠️ **Warning** - Test passed but with warnings
   - ⏭️ **Skipped** - Test was skipped
   - ❌ **Error** - Test execution failed

2. **Result Details**:
   - **Message**: Summary of what was checked
   - **Details**: JSON with metrics, samples, etc.
   - **Execution Time**: How long the test took
   - **Executed At**: Timestamp

3. **Latest Results Section**:
   - Shows most recent test execution results
   - Click on a result to see full details

---

## 🔄 Typical Workflow Examples

### Example 1: Daily Data Quality Check

**Scenario**: Validate daily sales data

1. **Create Suite**: "Daily Sales Validation"
2. **Add Tests**:
   - Test 1: **Row Count** - Should have ~10,000 sales records
   - Test 2: **Freshness** - Data updated within last 24 hours
   - Test 3: **Completeness** - Customer ID, amount, date are not null
   - Test 4: **Range** - Amount between $0 and $1,000,000
   - Test 5: **Schema** - Columns match expected structure
3. **Schedule**: Set up to run daily at 6 AM
4. **Monitor**: Check results dashboard each morning

### Example 2: Customer Data Validation

**Scenario**: Ensure customer data quality

1. **Create Suite**: "Customer Data Quality"
2. **Add Tests**:
   - Test 1: **Uniqueness** - Email addresses are unique
   - Test 2: **Format** - Email format is valid (regex)
   - Test 3: **Completeness** - Name, email, phone are not null
   - Test 4: **Range** - Age between 0-120
   - Test 5: **Duplicates** - No duplicate customer records
3. **Run**: Execute before loading to data warehouse
4. **Review**: Fix any issues before proceeding

### Example 3: API Data Validation

**Scenario**: Validate data from external API

1. **Create Suite**: "External API Data Check"
2. **Add Tests**:
   - Test 1: **Schema** - API response has expected structure
   - Test 2: **Row Count** - Expected number of records returned
   - Test 3: **Custom SQL** - Validate business rules
3. **Data Source**: Configure API endpoint
4. **Run**: Execute before processing API data

---

## 📊 Understanding Test Results

### Passed Test
```json
{
  "status": "passed",
  "message": "Row count is within expected range",
  "details": {
    "actual_count": 1005,
    "expected_count": 1000,
    "tolerance": 10
  }
}
```

### Failed Test
```json
{
  "status": "failed",
  "message": "Row count is outside expected range",
  "details": {
    "actual_count": 850,
    "expected_count": 1000,
    "tolerance": 10,
    "difference": -150
  }
}
```

### Error Test
```json
{
  "status": "error",
  "message": "Could not connect to database",
  "details": {
    "error": "Connection timeout"
  }
}
```

---

## 🎯 Best Practices

### 1. Organize Tests by Purpose
- Create separate suites for different data sources
- Group related tests together
- Use descriptive names

### 2. Start Simple
- Begin with basic tests (row count, schema)
- Add complexity gradually
- Test one thing at a time

### 3. Set Appropriate Severity
- **Error**: Critical issues that block processing
- **Warning**: Issues that should be reviewed
- **Info**: Informational checks

### 4. Use Descriptive Names
- ❌ Bad: "Test 1", "Check data"
- ✅ Good: "Validate customer email format", "Check sales data freshness"

### 5. Document Your Tests
- Add descriptions explaining what each test validates
- Include expected behavior
- Note any business rules

### 6. Schedule Regular Runs
- Set up schedules for critical tests
- Run before important data loads
- Monitor results regularly

---

## 🔧 Troubleshooting

### Test Fails to Run

**Issue**: "Could not load data"
- **Fix**: Check data source configuration
- Verify file paths, database connections, or API endpoints
- Ensure credentials are correct

### Test Always Fails

**Issue**: Test criteria too strict
- **Fix**: Adjust tolerance/threshold values
- Review expected values
- Check if data actually meets criteria

### Results Not Showing

**Issue**: Tests run but no results appear
- **Fix**: Refresh the page
- Check browser console for errors
- Verify database connection

---

## 📈 Next Steps

1. ✅ **Create your first test suite**
2. ✅ **Add a simple test** (start with Row Count or Schema)
3. ✅ **Run the test** and view results
4. ✅ **Add more tests** as needed
5. ✅ **Schedule tests** for automation
6. ✅ **Monitor results** regularly

---

## 🎉 You're Ready!

The Testing Platform is now set up and ready to use. Start by creating your first test suite and adding a simple test to get familiar with the workflow.

**Quick Start:**
1. Click **"+ New Test Suite"**
2. Name it: "My First Suite"
3. Add a test: "Check data exists" (Row Count test)
4. Run it and see the results!

---

**Happy Testing! 🚀**
