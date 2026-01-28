#!/usr/bin/env python3
"""
Quick verification script for Testing Platform setup.

Run this to check if all components are properly installed and configured.
"""

import sys
import os

def check_imports():
    """Check if all required modules can be imported"""
    print("🔍 Checking imports...")
    
    checks = {
        "app.models.testing": ["TestSuite", "Test", "TestResult", "TestExecution", "TestSchedule"],
        "app.schemas.testing": ["TestSuiteCreate", "TestCreate", "TestExecutionRequest"],
        "app.services.test_validator": ["TestValidator"],
        "app.services.test_executor": ["TestExecutor"],
        "app.routers.testing": ["router"],
        "app.database": ["engine", "Base", "get_db"],
    }
    
    all_passed = True
    for module_name, attributes in checks.items():
        try:
            module = __import__(module_name, fromlist=attributes)
            for attr in attributes:
                if not hasattr(module, attr):
                    print(f"  ❌ {module_name}.{attr} not found")
                    all_passed = False
                else:
                    print(f"  ✅ {module_name}.{attr}")
        except ImportError as e:
            print(f"  ❌ Failed to import {module_name}: {e}")
            all_passed = False
    
    return all_passed

def check_files():
    """Check if all required files exist"""
    print("\n📁 Checking files...")
    
    files = [
        "app/models/testing.py",
        "app/schemas/testing.py",
        "app/services/test_validator.py",
        "app/services/test_executor.py",
        "app/routers/testing.py",
        "templates/tools/testing.html",
        "migrations/create_testing_tables.py",
    ]
    
    all_exist = True
    for file_path in files:
        if os.path.exists(file_path):
            print(f"  ✅ {file_path}")
        else:
            print(f"  ❌ {file_path} not found")
            all_exist = False
    
    return all_exist

def check_database():
    """Check database connection and tables"""
    print("\n🗄️  Checking database...")
    
    try:
        from app.database import engine, Base
        from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule
        
        # Try to connect
        with engine.connect() as conn:
            print("  ✅ Database connection successful")
        
        # Check if tables exist (by inspecting metadata)
        tables = Base.metadata.tables.keys()
        required_tables = {"test_suites", "tests", "test_results", "test_executions", "test_schedules"}
        
        missing_tables = required_tables - set(tables)
        if missing_tables:
            print(f"  ⚠️  Missing tables: {missing_tables}")
            print(f"     Run: python migrations/create_testing_tables.py")
            return False
        else:
            print(f"  ✅ All required tables exist")
            return True
            
    except Exception as e:
        print(f"  ❌ Database check failed: {e}")
        return False

def check_integration():
    """Check if router is integrated in main.py"""
    print("\n🔗 Checking integration...")
    
    try:
        with open("app/main.py", "r") as f:
            content = f.read()
            
        checks = [
            ("testing", "from app.routers import" in content and "testing" in content),
            ("router included", "testing.router" in content or "app.include_router(testing" in content),
        ]
        
        all_passed = True
        for check_name, passed in checks:
            if passed:
                print(f"  ✅ {check_name}")
            else:
                print(f"  ❌ {check_name}")
                all_passed = False
        
        return all_passed
    except Exception as e:
        print(f"  ❌ Integration check failed: {e}")
        return False

def main():
    """Run all verification checks"""
    print("=" * 60)
    print("🧪 Testing Platform Verification")
    print("=" * 60)
    
    results = {
        "Imports": check_imports(),
        "Files": check_files(),
        "Database": check_database(),
        "Integration": check_integration(),
    }
    
    print("\n" + "=" * 60)
    print("📊 Summary")
    print("=" * 60)
    
    for check_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{check_name}: {status}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✨ All checks passed! Testing Platform is ready to use.")
        print("\nNext steps:")
        print("  1. Start the server: python -m uvicorn app.main:app --reload")
        print("  2. Visit: http://localhost:8000/tools/testing")
    else:
        print("⚠️  Some checks failed. Please review the errors above.")
        if not results["Database"]:
            print("\n💡 Tip: Run 'python migrations/create_testing_tables.py' to create tables")
    print("=" * 60)
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())
