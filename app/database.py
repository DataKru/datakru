from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

# Database configuration with SQLite fallback
DATABASE_URL = os.getenv("DATABASE_URL")

# If DATABASE_URL has unsubstituted placeholders (e.g. $(MYSQL_USER)) or is missing, build from components (URL-encode so @, :, / in password are safe)
_user = os.getenv("MYSQL_USER")
_password = os.getenv("MYSQL_PASSWORD")
_database = os.getenv("MYSQL_DATABASE")
_host = os.getenv("MYSQL_HOST", "mysql-service")
_port = os.getenv("MYSQL_PORT", "3306")
if _user and _password and _database:
    _built = f"mysql+pymysql://{quote_plus(_user)}:{quote_plus(_password)}@{_host}:{_port}/{quote_plus(_database)}"
    # Prefer MYSQL_* in Kubernetes (avoids broken DATABASE_URL when password contains @, :, etc.)
    if not DATABASE_URL or "$(" in (DATABASE_URL or ""):
        DATABASE_URL = _built
        print("📝 Using database from MYSQL_* env vars")
    elif DATABASE_URL != _built:
        DATABASE_URL = _built
        print("📝 Using database from MYSQL_* env vars (overrides DATABASE_URL)")

if not DATABASE_URL:
    # Default to SQLite if no DATABASE_URL is provided
    DATABASE_URL = "sqlite:///./dataengineering_app.db"
    print("📝 Using SQLite database (default)")
else:
    # Never print the credentials part of the URL (user:password@) - only the driver.
    print(f"📝 Using configured database: {DATABASE_URL.split('://')[0]}://***")

# Create engine with appropriate settings
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # Prevent "MySQL server has gone away" / Broken pipe: ping before use, recycle before server closes idle conns
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close() 