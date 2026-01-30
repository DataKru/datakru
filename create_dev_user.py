#!/usr/bin/env python3
"""
Create a user in the dev database.

Usage:
    python create_dev_user.py
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
# Import all models to ensure relationships are set up
from app.models.user import User
from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule
from app.services.auth import get_password_hash

def create_user(username, email, password, full_name=None, is_admin=False):
    """Create a user in the database"""
    db = SessionLocal()
    try:
        # Check if user already exists
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            print(f"⚠️  User '{username}' already exists!")
            return False
        
        # Create new user
        user = User(
            username=username,
            email=email,
            hashed_password=get_password_hash(password),
            full_name=full_name or username,
            is_active=True,
            is_admin=is_admin
        )
        db.add(user)
        db.commit()
        print(f"✅ User created successfully!")
        print(f"   Username: {user.username}")
        print(f"   Email: {user.email}")
        print(f"   Admin: {user.is_admin}")
        return True
    except Exception as e:
        print(f"❌ Error creating user: {e}")
        db.rollback()
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    print("=" * 60)
    print("Create User in Dev Database")
    print("=" * 60)
    print()
    
    # Get user input
    username = input("Username: ").strip()
    if not username:
        print("❌ Username is required")
        sys.exit(1)
    
    email = input("Email: ").strip()
    if not email:
        print("❌ Email is required")
        sys.exit(1)
    
    password = input("Password: ").strip()
    if not password:
        print("❌ Password is required")
        sys.exit(1)
    
    full_name = input("Full Name (optional): ").strip() or None
    
    is_admin_input = input("Is Admin? (y/n, default: n): ").strip().lower()
    is_admin = is_admin_input == 'y'
    
    print()
    print("Creating user...")
    print()
    
    success = create_user(username, email, password, full_name, is_admin)
    
    if success:
        print()
        print("=" * 60)
        print("✅ User created! You can now login at:")
        print("   http://dev.datakru.com/auth/login")
        print("=" * 60)
    else:
        sys.exit(1)
