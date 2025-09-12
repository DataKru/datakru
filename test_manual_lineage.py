#!/usr/bin/env python3
"""
Test script to manually create lineage data
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.utils.datakru_lineage_tracker import DataKruLineageTracker

def test_manual_lineage():
    """Test manual lineage tracking"""
    
    print("🔍 TESTING MANUAL LINEAGE TRACKING")
    print("=" * 50)
    
    # Initialize tracker
    tracker = DataKruLineageTracker()
    
    # Test data ingestion tracking
    print("\n📊 Testing data ingestion tracking...")
    try:
        run_id = tracker.track_data_ingestion(
            file_name="test_file.csv",
            file_path="/tmp/test_file.csv",
            file_size=1024,
            columns=["col1", "col2", "col3"],
            row_count=100,
            user_id="test_user_123"
        )
        print(f"✅ Ingestion tracking successful: {run_id}")
    except Exception as e:
        print(f"❌ Ingestion tracking failed: {e}")
        return
    
    # Test quality tracking
    print("\n🔍 Testing quality tracking...")
    try:
        run_id = tracker.track_quality_check(
            file_name="test_file.csv",
            quality_results={"completeness": 95, "accuracy": 98},
            user_id="test_user_123"
        )
        print(f"✅ Quality tracking successful: {run_id}")
    except Exception as e:
        print(f"❌ Quality tracking failed: {e}")
    
    # Test EDA tracking
    print("\n📈 Testing EDA tracking...")
    try:
        run_id = tracker.track_eda_analysis(
            file_name="test_file.csv",
            analysis_type="descriptive",
            user_id="test_user_123"
        )
        print(f"✅ EDA tracking successful: {run_id}")
    except Exception as e:
        print(f"❌ EDA tracking failed: {e}")
    
    # Check results
    print("\n📊 Checking results...")
    summary = tracker.get_lineage_summary()
    print(f"Status: {summary.get('status')}")
    print(f"Datasets count: {summary.get('datasets_count', 0)}")
    print(f"Jobs count: {summary.get('jobs_count', 0)}")
    print(f"Runs count: {summary.get('runs_count', 0)}")
    
    if summary.get('datasets'):
        print(f"Sample dataset: {summary['datasets'][0]}")
    
    if summary.get('jobs'):
        print(f"Sample job: {summary['jobs'][0]}")
    
    if summary.get('runs'):
        print(f"Sample run: {summary['runs'][0]}")
    
    print("\n✅ Manual test complete!")

if __name__ == "__main__":
    test_manual_lineage()
