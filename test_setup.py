#!/usr/bin/env python3
"""Quick verification script for testing platform setup"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("🔍 Verifying Testing Platform Setup...")
print()

# 1. Check models
try:
    from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule
    print("✅ Models imported successfully")
except Exception as e:
    print(f"❌ Models import failed: {e}")
    sys.exit(1)

# 2. Check schemas
try:
    from app.schemas.testing import TestSuiteCreate, TestResponse
    print("✅ Schemas imported successfully")
except Exception as e:
    print(f"❌ Schemas import failed: {e}")
    sys.exit(1)

# 3. Check services
try:
    from app.services.test_validator import TestValidator
    from app.services.test_executor import TestExecutor
    print("✅ Services imported successfully")
except Exception as e:
    print(f"❌ Services import failed: {e}")
    sys.exit(1)

# 4. Check router
try:
    from app.routers import testing
    print("✅ Router imported successfully")
except Exception as e:
    print(f"❌ Router import failed: {e}")
    sys.exit(1)

# 5. Check database tables
try:
    from app.database import engine
    from app.models.testing import TestSuite
    from sqlalchemy import inspect
    
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    required_tables = ['test_suites', 'tests', 'test_results', 'test_executions', 'test_schedules']
    missing = [t for t in required_tables if t not in tables]
    
    if missing:
        print(f"❌ Missing tables: {missing}")
        print("   Run: python migrations/create_testing_tables.py")
        sys.exit(1)
    else:
        print("✅ All database tables exist")
except Exception as e:
    print(f"⚠️  Database check: {e}")
    print("   (This is OK if database isn't set up yet)")

print()
print("✨ All code checks passed! Testing platform code is ready.")
print()
print("Next steps:")
print("1. Ensure database tables are created: python migrations/create_testing_tables.py")
print("2. Start server: python main.py")
print("3. Login at: http://localhost:8000/auth/login")
print("4. Access: http://localhost:8000/tools/testing")
