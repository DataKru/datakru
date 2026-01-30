# 📁 Testing Platform - Data Sources Guide

## 🎯 Understanding File Paths

The **File Path** field asks for the **location** of your data file on the server where the application is running.

---

## 📂 Where to Get File Paths

### Option 1: Use Files Already on Server

If you have files on your server at `/opt/datakru/datakru_dev/uploads/`:

**Example paths:**
```
/opt/datakru/datakru_dev/uploads/sales_data.csv
/opt/datakru/datakru_dev/uploads/customers.parquet
/opt/datakru/datakru_dev/uploads/products.xlsx
```

### Option 2: Upload Files First

1. **Upload via Data Ingestion Tool**:
   - Go to: `http://dev.datakru.com/tools/ingestion`
   - Upload your CSV/Excel file
   - Note the path where it's saved (usually in `uploads/` directory)

2. **Upload via SCP** (from your local machine):
   ```bash
   # Upload file to server
   scp /path/to/your/local/file.csv root@206.189.130.253:/opt/datakru/datakru_dev/uploads/
   
   # Then use path:
   /opt/datakru/datakru_dev/uploads/file.csv
   ```

### Option 3: Use Database Instead (Recommended)

Instead of file path, use **Database** as data source:

1. Change **Data Source Type** to: `Database`
2. Fill in:
   ```json
   {
     "connection_string": "mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev",
     "table_name": "your_table_name",
     "query": "SELECT * FROM your_table_name"
   }
   ```

**This is easier** - no file paths needed!

### Option 4: Use API Endpoint

1. Change **Data Source Type** to: `API`
2. Fill in:
   ```json
   {
     "url": "https://api.example.com/data",
     "method": "GET",
     "headers": {}
   }
   ```

---

## 🔍 Finding File Paths on Server

### Check Uploads Directory

```bash
# On server
ls -la /opt/datakru/datakru_dev/uploads/

# Or check where files are stored
find /opt/datakru/datakru_dev -name "*.csv" -o -name "*.xlsx"
```

### Common Upload Locations

- `/opt/datakru/datakru_dev/uploads/` - Main uploads directory
- `/opt/datakru/datakru_dev/static/reports/` - Report files
- `/tmp/` - Temporary files

---

## 💡 Recommended: Use Database

**Instead of file paths, use database tables:**

1. **Data Source Type**: Select `Database`
2. **Connection String**: 
   ```
   mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
   ```
3. **Table Name**: Your table name (e.g., `customers`, `sales`, etc.)
4. **Query** (optional): `SELECT * FROM your_table`

**Benefits:**
- ✅ No file path management
- ✅ Always up-to-date data
- ✅ Easier to maintain
- ✅ Better for production

---

## 📝 Example Configurations

### Example 1: CSV File on Server

**Data Source Type**: `File`
**File Path**: `/opt/datakru/datakru_dev/uploads/sales_2024.csv`

### Example 2: Database Table

**Data Source Type**: `Database`
**Config**:
```json
{
  "connection_string": "mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev",
  "table_name": "customers",
  "query": "SELECT * FROM customers WHERE created_at >= DATE_SUB(NOW(), INTERVAL 1 DAY)"
}
```

### Example 3: API Endpoint

**Data Source Type**: `API`
**Config**:
```json
{
  "url": "https://api.example.com/v1/customers",
  "method": "GET",
  "headers": {
    "Authorization": "Bearer your_token"
  }
}
```

---

## 🚀 Quick Start Recommendation

**For your first test, use Database:**

1. **Data Source Type**: `Database`
2. **Connection String**: 
   ```
   mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
   ```
3. **Table Name**: Any table you have (e.g., `users`, `test_suites`, etc.)
4. **Test Config**: 
   ```json
   {
     "expected_count": 10,
     "tolerance": 5
   }
   ```

This way you don't need to worry about file paths!

---

## ❓ Still Need File Path?

If you must use a file:

1. **Upload it first** via Data Ingestion tool
2. **Note the path** where it's saved
3. **Use that path** in the test configuration

Or **create a test file**:

```bash
# On server
cd /opt/datakru/datakru_dev/uploads/
echo "id,name,email
1,John,john@example.com
2,Jane,jane@example.com" > test_data.csv

# Then use path:
/opt/datakru/datakru_dev/uploads/test_data.csv
```

---

**Recommendation: Start with Database data source - it's simpler!** 🎯
