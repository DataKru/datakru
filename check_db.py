#!/usr/bin/env python3
"""
Database inspection script for DataKru Portal
"""

import sqlite3
import os
from tabulate import tabulate
from app.database import DATABASE_URL

def check_database():
    print("🗄️  DataKru Portal - Database Inspector")
    print("=" * 50)
    
    # Database info
    if DATABASE_URL.startswith("sqlite"):
        db_file = DATABASE_URL.replace("sqlite:///./", "")
        print(f"📁 Database Type: SQLite")
        print(f"📁 Database File: {db_file}")
        print(f"📁 File Size: {os.path.getsize(db_file) / 1024:.1f} KB")
        
        # Connect to database
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # Get tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print(f"📊 Tables: {[table[0] for table in tables]}")
        
    else:
        print(f"📁 Database Type: MySQL/PostgreSQL")
        print(f"📁 Connection: {DATABASE_URL.split('@')[0]}@***")
    
    print("\n" + "=" * 50)
    
    # Users table details
    if DATABASE_URL.startswith("sqlite"):
        print("👥 USERS TABLE:")
        print("-" * 30)
        
        # Get table schema
        cursor.execute("PRAGMA table_info(users);")
        schema = cursor.fetchall()
        
        print("📋 Table Schema:")
        schema_headers = ["Column", "Type", "NotNull", "Default", "PrimaryKey"]
        schema_data = [[row[1], row[2], bool(row[3]), row[4], bool(row[5])] for row in schema]
        print(tabulate(schema_data, headers=schema_headers, tablefmt="grid"))
        
        print("\n👤 User Records:")
        cursor.execute("SELECT id, username, email, full_name, is_active, is_admin, created_at FROM users ORDER BY id;")
        users = cursor.fetchall()
        
        if users:
            headers = ["ID", "Username", "Email", "Full Name", "Active", "Admin", "Created"]
            user_data = []
            for user in users:
                user_data.append([
                    user[0],
                    user[1],
                    user[2],
                    user[3] or "N/A",
                    "✅" if user[4] else "❌",
                    "👑" if user[5] else "👤",
                    user[6][:19] if user[6] else "N/A"  # Trim datetime
                ])
            
            print(tabulate(user_data, headers=headers, tablefmt="grid"))
            
            # Statistics
            total_users = len(users)
            admin_users = sum(1 for user in users if user[5])
            active_users = sum(1 for user in users if user[4])
            
            print(f"\n📊 Statistics:")
            print(f"   Total Users: {total_users}")
            print(f"   Admin Users: {admin_users}")
            print(f"   Active Users: {active_users}")
            print(f"   Regular Users: {total_users - admin_users}")
            
        else:
            print("❌ No users found in database")
        
        conn.close()
    
    print("\n" + "=" * 50)
    print("🔧 Quick Commands:")
    print("   View all users: sqlite3 dataengineering_app.db 'SELECT * FROM users;'")
    print("   Add admin user: python init_db.py")
    print("   Reset database: rm dataengineering_app.db && python init_db.py --create-db")
    print("   Check tables: sqlite3 dataengineering_app.db '.tables'")

def main():
    try:
        check_database()
    except Exception as e:
        print(f"❌ Error checking database: {e}")
        print("💡 Make sure the database is initialized: python init_db.py --create-db")

if __name__ == "__main__":
    main() 