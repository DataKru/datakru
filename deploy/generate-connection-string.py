#!/usr/bin/env python3
"""
Generate Connection Strings for Cloud Database
Supports MySQL, PostgreSQL, and generates Metabase-compatible strings
"""
import urllib.parse
import sys

def generate_connection_strings(host, port, database, username, password, db_type="mysql", use_ssl=True):
    """Generate various connection string formats"""
    
    # URL encode password (in case it has special characters)
    encoded_password = urllib.parse.quote_plus(password)
    encoded_username = urllib.parse.quote_plus(username)
    
    if db_type.lower() == "mysql":
        # JDBC Connection String (for Metabase)
        ssl_params = "useSSL=true&requireSSL=true" if use_ssl else "useSSL=false"
        jdbc_string = f"jdbc:mysql://{host}:{port}/{database}?user={encoded_username}&password={encoded_password}&{ssl_params}"
        
        # MySQL Command Line
        mysql_cmd = f"mysql -h {host} -P {port} -u {username} -p'{password}' {database}"
        
        # Python SQLAlchemy
        sqlalchemy_string = f"mysql+pymysql://{encoded_username}:{encoded_password}@{host}:{port}/{database}?charset=utf8mb4"
        
        # Node.js mysql2
        nodejs_string = f"mysql://{encoded_username}:{encoded_password}@{host}:{port}/{database}"
        
    elif db_type.lower() == "postgresql" or db_type.lower() == "postgres":
        # JDBC Connection String
        jdbc_string = f"jdbc:postgresql://{host}:{port}/{database}?user={encoded_username}&password={encoded_password}&sslmode=require"
        
        # PostgreSQL Command Line
        mysql_cmd = f"psql -h {host} -p {port} -U {username} -d {database}"
        
        # Python SQLAlchemy
        sqlalchemy_string = f"postgresql://{encoded_username}:{encoded_password}@{host}:{port}/{database}"
        
        # Node.js pg
        nodejs_string = f"postgresql://{encoded_username}:{encoded_password}@{host}:{port}/{database}"
    else:
        raise ValueError(f"Unsupported database type: {db_type}")
    
    return {
        "jdbc": jdbc_string,
        "command_line": mysql_cmd,
        "sqlalchemy": sqlalchemy_string,
        "nodejs": nodejs_string,
        "host": host,
        "port": port,
        "database": database,
        "username": username
    }

def main():
    print("=" * 60)
    print("Connection String Generator")
    print("=" * 60)
    print()
    
    # Get input
    db_type = input("Database type [mysql/postgres]: ").strip() or "mysql"
    host = input("Database host: ").strip()
    port = input(f"Port [{3306 if db_type == 'mysql' else 5432}]: ").strip() or (3306 if db_type == 'mysql' else 5432)
    database = input("Database name: ").strip()
    username = input("Username: ").strip()
    password = input("Password: ").strip()
    use_ssl = input("Use SSL? [Y/n]: ").strip().lower() != 'n'
    
    print()
    print("=" * 60)
    print("Generated Connection Strings")
    print("=" * 60)
    print()
    
    strings = generate_connection_strings(host, port, database, username, password, db_type, use_ssl)
    
    print("1. JDBC (for Metabase):")
    print(f"   {strings['jdbc']}")
    print()
    
    print("2. Command Line:")
    print(f"   {strings['command_line']}")
    print()
    
    print("3. Python SQLAlchemy:")
    print(f"   {strings['sqlalchemy']}")
    print()
    
    print("4. Node.js:")
    print(f"   {strings['nodejs']}")
    print()
    
    print("=" * 60)
    print("For Metabase:")
    print("=" * 60)
    print("Copy the JDBC connection string above and paste it in Metabase")
    print("when adding a new database, or use these details:")
    print()
    print(f"  Host: {strings['host']}")
    print(f"  Port: {strings['port']}")
    print(f"  Database: {strings['database']}")
    print(f"  Username: {strings['username']}")
    print(f"  Password: {'*' * len(password)}")
    print()

if __name__ == "__main__":
    main()
