#!/usr/bin/env python3
"""
Debug script to test Marquez integration and lineage tracking
"""

import sys
import json
import requests
from app.utils.marquez_client import DataKruLineageTracker, MarquezClient

def test_marquez_connection():
    """Test basic Marquez connectivity"""
    print("🔍 Testing Marquez Connection...")
    
    try:
        response = requests.get("http://127.0.0.1:5000/api/v1/namespaces")
        if response.status_code == 200:
            print("✅ Marquez API is accessible")
            namespaces = response.json()
            print(f"📋 Available namespaces: {namespaces}")
        else:
            print(f"❌ Marquez API error: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ Failed to connect to Marquez: {e}")

def test_lineage_tracking():
    """Test lineage tracking functionality"""
    print("\n🔍 Testing Lineage Tracking...")
    
    try:
        tracker = DataKruLineageTracker()
        
        # Test tracking a simple data ingestion
        print("📝 Creating test lineage data...")
        run_id = tracker.track_data_ingestion(
            file_name="test_file.csv",
            file_path="/uploads/test_file.csv", 
            file_size=1024,
            columns=["id", "name", "value"],
            row_count=100,
            user_id="test_user"
        )
        
        print(f"✅ Lineage tracking started with run_id: {run_id}")
        
        # Complete the ingestion
        tracker.complete_data_ingestion(
            file_name="test_file.csv",
            user_id="test_user",
            run_id=run_id,
            processed_columns=["id", "name", "value"],
            processed_row_count=100
        )
        
        print("✅ Lineage tracking completed")
        
    except Exception as e:
        print(f"❌ Lineage tracking failed: {e}")
        import traceback
        traceback.print_exc()

def test_lineage_retrieval():
    """Test lineage data retrieval"""
    print("\n🔍 Testing Lineage Retrieval...")
    
    try:
        tracker = DataKruLineageTracker()
        
        # Test getting lineage data
        lineage = tracker.get_data_lineage("test_file.csv")
        print(f"📊 Lineage data: {json.dumps(lineage, indent=2)}")
        
        # Test getting user activity
        activities = tracker.get_user_activity("test_user")
        print(f"📈 User activities: {json.dumps(activities, indent=2)}")
        
    except Exception as e:
        print(f"❌ Lineage retrieval failed: {e}")
        import traceback
        traceback.print_exc()

def test_marquez_ui_data():
    """Check what data is actually in Marquez"""
    print("\n🔍 Checking Marquez UI Data...")
    
    try:
        client = MarquezClient()
        
        # Check namespaces
        response = client._make_request("GET", "namespaces")
        print(f"📋 Namespaces: {json.dumps(response, indent=2)}")
        
        # Check datasets in datakru namespace
        response = client._make_request("GET", "namespaces/datakru/datasets")
        print(f"📊 Datasets: {json.dumps(response, indent=2)}")
        
        # Check jobs in datakru namespace  
        response = client._make_request("GET", "namespaces/datakru/jobs")
        print(f"⚙️ Jobs: {json.dumps(response, indent=2)}")
        
    except Exception as e:
        print(f"❌ Failed to check Marquez data: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("🚀 DataKru Lineage Debug Tool")
    print("=" * 50)
    
    test_marquez_connection()
    test_lineage_tracking()
    test_lineage_retrieval()
    test_marquez_ui_data()
    
    print("\n🎉 Debug completed!")
    print("\n💡 To see data in Marquez UI, visit: http://206.189.130.253:3000")
