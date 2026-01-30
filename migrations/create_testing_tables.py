"""
Migration script to create testing platform tables.

Run this script to create all the necessary database tables for the testing platform.

Usage:
    python migrations/create_testing_tables.py
"""

import sys
import os

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine, Base
from app.models.testing import TestSuite, Test, TestResult, TestExecution, TestSchedule
from app.models.user import User  # Import to ensure User table exists

def create_testing_tables():
    """Create all testing platform tables"""
    try:
        print("🔄 Creating testing platform tables...")
        
        # Create all tables defined in Base
        Base.metadata.create_all(bind=engine)
        
        print("✅ Successfully created testing platform tables!")
        print("\nCreated tables:")
        print("  - test_suites")
        print("  - tests")
        print("  - test_results")
        print("  - test_executions")
        print("  - test_schedules")
        print("\n✨ Migration complete!")
        
    except Exception as e:
        print(f"❌ Error creating tables: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    create_testing_tables()
