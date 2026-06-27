#!/usr/bin/env python3
"""
Database initialization script for the Data Engineering Portal.
This script creates the database tables and adds a default admin user.
"""

import os
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base, DATABASE_URL
from app.models.user import User
import app.models.consulting_inquiry  # noqa: F401
from app.services.auth import create_user

def init_database():
    """Initialize the database with tables and default data"""
    print("🔧 Initializing database...")
    
    # Create engine
    engine = create_engine(DATABASE_URL)
    
    # Create all tables
    print("📊 Creating database tables...")
    Base.metadata.create_all(bind=engine)
    
    # Create session
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        # Check if admin user already exists
        admin_user = db.query(User).filter(User.username == "admin").first()
        
        if not admin_user:
            print("👤 Creating default admin user...")
            # Create default admin user
            admin_user = User(
                username="admin",
                email="admin@dataengineering.com",
                hashed_password="$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW",  # "secret"
                full_name="System Administrator",
                is_active=True,
                is_admin=True
            )
            db.add(admin_user)
            db.commit()
            print("✅ Default admin user created!")
            print("   Username: admin")
            print("   Password: secret")
            print("   Email: admin@dataengineering.com")
        else:
            print("ℹ️  Admin user already exists")
        
        # Create a test user
        test_user = db.query(User).filter(User.username == "testuser").first()
        if not test_user:
            print("👤 Creating test user...")
            test_user = User(
                username="testuser",
                email="test@dataengineering.com",
                hashed_password="$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW",  # "secret"
                full_name="Test User",
                is_active=True,
                is_admin=False
            )
            db.add(test_user)
            db.commit()
            print("✅ Test user created!")
            print("   Username: testuser")
            print("   Password: secret")
            print("   Email: test@dataengineering.com")
        else:
            print("ℹ️  Test user already exists")
            
    except Exception as e:
        print(f"❌ Error creating users: {e}")
        db.rollback()
    finally:
        db.close()
    
    print("🎉 Database initialization completed!")

def check_database_connection():
    """Check if database connection is working"""
    try:
        engine = create_engine(DATABASE_URL)
        connection = engine.connect()
        connection.close()
        print("✅ Database connection successful!")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print("💡 Make sure MySQL is running and the database exists")
        print(f"💡 Connection string: {DATABASE_URL}")
        return False

def create_database():
    """Create the database if it doesn't exist"""
    try:
        if DATABASE_URL.startswith("sqlite"):
            # SQLite databases are created automatically
            print("✅ SQLite database will be created automatically")
            return True
        else:
            # Extract database name from URL for MySQL/PostgreSQL
            db_name = DATABASE_URL.split("/")[-1]
            base_url = DATABASE_URL.rsplit("/", 1)[0]
            
            # Connect to MySQL without database name
            engine = create_engine(base_url)
            connection = engine.connect()
            
            # Create database if it doesn't exist
            from sqlalchemy import text
            connection.execute(text(f"CREATE DATABASE IF NOT EXISTS {db_name}"))
            connection.close()
            print(f"✅ Database '{db_name}' created or already exists")
            return True
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Data Engineering Portal - Database Setup")
    print("=" * 50)
    
    # Check if we should create the database
    if "--create-db" in sys.argv:
        if not create_database():
            sys.exit(1)
    
    # Check database connection
    if not check_database_connection():
        print("\n💡 Try running with --create-db flag to create the database:")
        print("   python init_db.py --create-db")
        sys.exit(1)
    
    # Initialize database
    init_database()
    
    print("\n🔗 You can now start the application:")
    print("   python main.py")
    print("\n🌐 Access the application at:")
    print("   http://localhost:8000")
    print("   Login: http://localhost:8000/auth/login")
    print("   Register: http://localhost:8000/auth/register") 