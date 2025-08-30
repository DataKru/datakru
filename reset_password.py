#!/usr/bin/env python3
"""
Password reset script for DataKru users
"""
import sys
import os
sys.path.append('/opt/datakru/datakru')

from passlib.context import CryptContext
import mysql.connector

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def reset_user_password(username: str, new_password: str):
    """Reset a user's password in the database"""
    try:
        # Connect to database
        conn = mysql.connector.connect(
            host='localhost',
            user='datakru_user',
            password='DataKru2024#',
            database='datakru_db'
        )
        cursor = conn.cursor()
        
        # Hash the new password
        hashed_password = hash_password(new_password)
        
        # Update the password
        cursor.execute(
            "UPDATE users SET hashed_password = %s WHERE username = %s",
            (hashed_password, username)
        )
        
        if cursor.rowcount > 0:
            conn.commit()
            print(f"✅ Password updated successfully for user: {username}")
            return True
        else:
            print(f"❌ User not found: {username}")
            return False
            
    except Exception as e:
        print(f"❌ Error updating password: {e}")
        return False
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python reset_password.py <username> <new_password>")
        sys.exit(1)
    
    username = sys.argv[1]
    new_password = sys.argv[2]
    
    print(f"🔧 Resetting password for user: {username}")
    success = reset_user_password(username, new_password)
    
    if success:
        print("🎉 Password reset completed!")
        print(f"You can now login with:")
        print(f"Username: {username}")
        print(f"Password: {new_password}")
    else:
        print("❌ Password reset failed!")
        sys.exit(1)
