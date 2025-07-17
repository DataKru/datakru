# How to Run DataKru Portal Locally

## 🎯 **RECOMMENDED: Option 1 - SQLite (Easiest)**

This is the simplest way to get started quickly:

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Initialize database (SQLite - no setup required)
python init_db.py --create-db

# 3. Start the application
python main.py
```

**Access the application:**
- **Main Portal**: http://localhost:8000
- **Login**: http://localhost:8000/auth/login
- **Register**: http://localhost:8000/auth/register

**Default Users:**
- Admin: `admin` / `secret`
- Test User: `testuser` / `secret`

---

## 🐳 **Option 2 - Docker with MySQL (Best for Production-like Setup)**

This gives you a complete environment with MySQL database:

```bash
# 1. Start everything with Docker Compose
docker-compose up -d

# 2. Wait for services to start (about 30 seconds)
docker-compose logs -f

# 3. Initialize the database (first time only)
docker-compose exec app python init_db.py --create-db
```

**Access the application:**
- **Main Portal**: http://localhost:8000
- **MySQL**: localhost:3306 (root/password)

**To stop:**
```bash
docker-compose down
```

---

## 💻 **Option 3 - Two Terminal Tabs (MySQL + App separately)**

### Terminal Tab 1 - MySQL Database:

**Option 3a - MySQL via Docker:**
```bash
# Start MySQL in Docker
docker run --name mysql-dataeng \
  -e MYSQL_ROOT_PASSWORD=password \
  -e MYSQL_DATABASE=dataengineering_db \
  -p 3306:3306 \
  -d mysql:8.0
```

**Option 3b - MySQL via Homebrew (if installed):**
```bash
# Install MySQL (if not installed)
brew install mysql

# Start MySQL service
brew services start mysql

# Create database
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS dataengineering_db;"
```

### Terminal Tab 2 - FastAPI Application:
```bash
# 1. Set environment variable for MySQL
export DATABASE_URL="mysql+pymysql://root:password@localhost:3306/dataengineering_db"

# 2. Initialize database
python init_db.py --create-db

# 3. Start the application
python main.py
```

---

## 🛠 **Development Tips**

### **Quick Development Restart:**
```bash
# Stop application (Ctrl+C)
# Restart with auto-reload
python main.py
```

### **Reset Database:**
```bash
# SQLite
rm dataengineering_app.db
python init_db.py --create-db

# MySQL
mysql -u root -p -e "DROP DATABASE dataengineering_db; CREATE DATABASE dataengineering_db;"
python init_db.py --create-db
```

### **View Logs:**
```bash
# Docker logs
docker-compose logs -f app
docker-compose logs -f mysql

# Application logs are shown in terminal
```

---

## 🚀 **Which Option Should You Choose?**

### **For Quick Testing & Development:**
✅ **Option 1 (SQLite)** - Zero setup, works immediately

### **For Production-like Environment:**
✅ **Option 2 (Docker)** - Complete isolated environment, easy to share

### **For Learning/Understanding:**
✅ **Option 3 (Two Tabs)** - See each component, more control

---

## 🔧 **Troubleshooting**

### **Common Issues:**

1. **Port 8000 already in use:**
   ```bash
   # Find and kill process
   lsof -ti:8000 | xargs kill -9
   ```

2. **MySQL connection refused:**
   ```bash
   # Check if MySQL is running
   docker ps  # for Docker
   brew services list | grep mysql  # for Homebrew
   ```

3. **Database initialization fails:**
   ```bash
   # Check database connection
   python -c "from app.database import engine; print(engine.connect())"
   ```

4. **Import errors:**
   ```bash
   # Reinstall dependencies
   pip install -r requirements.txt
   ```

---

## 📊 **Database Access**

### **SQLite:**
```bash
# View SQLite database
sqlite3 dataengineering_app.db
.tables
SELECT * FROM users;
```

### **MySQL:**
```bash
# Connect to MySQL
mysql -h localhost -u root -p dataengineering_db

# View tables
SHOW TABLES;
SELECT * FROM users;
```

---

## 🌐 **Available Endpoints**

- **Main Portal**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Login Page**: http://localhost:8000/auth/login
- **Register Page**: http://localhost:8000/auth/register
- **User Dashboard**: http://localhost:8000/auth/dashboard (protected) 