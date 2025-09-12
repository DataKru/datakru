#!/usr/bin/env python3
"""
Test script to check lineage data storage and retrieval
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.utils.datakru_lineage_tracker import DataKruLineageTracker

def test_lineage_data():
    """Test lineage data storage and retrieval"""
    
    print("🔍 TESTING LINEAGE DATA")
    print("=" * 50)
    
    # Initialize tracker
    tracker = DataKruLineageTracker()
    
    # Get lineage summary
    print("\n📊 Getting lineage summary...")
    summary = tracker.get_lineage_summary()
    
    print(f"Status: {summary.get('status')}")
    print(f"Namespace: {summary.get('namespace')}")
    print(f"Datasets count: {summary.get('datasets_count', 0)}")
    print(f"Jobs count: {summary.get('jobs_count', 0)}")
    print(f"Runs count: {summary.get('runs_count', 0)}")
    
    # Show sample data
    if summary.get('datasets'):
        print(f"\n📁 Sample dataset: {summary['datasets'][0]}")
    
    if summary.get('jobs'):
        print(f"⚙️ Sample job: {summary['jobs'][0]}")
    
    if summary.get('runs'):
        print(f"🏃 Sample run: {summary['runs'][0]}")
    
    # Test user activity
    print(f"\n👤 Getting user activity...")
    activities = tracker.get_user_activity("test_user")
    print(f"Activities count: {len(activities)}")
    
    if activities:
        print(f"Sample activity: {activities[0]}")
    
    print("\n✅ Test complete!")

if __name__ == "__main__":
    test_lineage_data()
