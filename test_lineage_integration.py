#!/usr/bin/env python3
"""
Test script to verify DataKru lineage integration with Marquez
"""

import requests
import json
import time
from datetime import datetime

# Configuration
BASE_URL = "http://localhost:8000"
MARQUEZ_API_URL = "http://localhost:5000"
MARQUEZ_UI_URL = "http://localhost:3000"

def test_marquez_connection():
    """Test connection to Marquez API"""
    print("🔍 Testing Marquez API connection...")
    try:
        response = requests.get(f"{MARQUEZ_API_URL}/api/v1/namespaces/datakru")
        if response.status_code == 200:
            print("✅ Marquez API is accessible")
            return True
        else:
            print(f"❌ Marquez API returned status {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Failed to connect to Marquez API: {e}")
        return False

def test_lineage_api_health():
    """Test DataKru lineage API health"""
    print("\n🔍 Testing DataKru lineage API health...")
    try:
        response = requests.get(f"{BASE_URL}/api/lineage/health")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Lineage API health: {data}")
            return data.get("marquez_connected", False)
        else:
            print(f"❌ Lineage API returned status {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Failed to connect to lineage API: {e}")
        return False

def test_marquez_ui():
    """Test Marquez UI accessibility"""
    print("\n🔍 Testing Marquez UI...")
    try:
        response = requests.get(f"{MARQUEZ_UI_URL}")
        if response.status_code == 200:
            print("✅ Marquez UI is accessible")
            return True
        else:
            print(f"❌ Marquez UI returned status {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Failed to connect to Marquez UI: {e}")
        return False

def test_lineage_tracking():
    """Test lineage tracking endpoints"""
    print("\n🔍 Testing lineage tracking endpoints...")
    
    # Test ingestion tracking
    print("  📤 Testing ingestion tracking...")
    try:
        ingestion_data = {
            "file_name": "test_data.csv",
            "file_size": 1024,
            "columns": '["col1", "col2", "col3"]',
            "row_count": 100
        }
        response = requests.post(f"{BASE_URL}/api/lineage/track-ingestion", data=ingestion_data)
        if response.status_code == 200:
            data = response.json()
            print(f"    ✅ Ingestion tracking: {data}")
            run_id = data.get("run_id")
        else:
            print(f"    ❌ Ingestion tracking failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"    ❌ Ingestion tracking error: {e}")
        return False
    
    # Test quality tracking
    print("  🔍 Testing quality tracking...")
    try:
        quality_data = {
            "file_name": "test_data.csv",
            "quality_checks": '["completeness", "uniqueness"]'
        }
        response = requests.post(f"{BASE_URL}/api/lineage/track-quality", data=quality_data)
        if response.status_code == 200:
            data = response.json()
            print(f"    ✅ Quality tracking: {data}")
        else:
            print(f"    ❌ Quality tracking failed: {response.status_code}")
    except Exception as e:
        print(f"    ❌ Quality tracking error: {e}")
    
    # Test transformation tracking
    print("  🔄 Testing transformation tracking...")
    try:
        transform_data = {
            "file_name": "test_data.csv",
            "transformation_type": "standardization"
        }
        response = requests.post(f"{BASE_URL}/api/lineage/track-transformation", data=transform_data)
        if response.status_code == 200:
            data = response.json()
            print(f"    ✅ Transformation tracking: {data}")
        else:
            print(f"    ❌ Transformation tracking failed: {response.status_code}")
    except Exception as e:
        print(f"    ❌ Transformation tracking error: {e}")
    
    return True

def test_data_lineage_search():
    """Test lineage search functionality"""
    print("\n🔍 Testing lineage search...")
    try:
        response = requests.get(f"{BASE_URL}/api/lineage/search?file_name=test_data.csv")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Lineage search: {data}")
            return True
        else:
            print(f"❌ Lineage search failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Lineage search error: {e}")
        return False

def test_recent_activity():
    """Test recent activity endpoint"""
    print("\n🔍 Testing recent activity...")
    try:
        response = requests.get(f"{BASE_URL}/api/lineage/recent-activity")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Recent activity: {data}")
            return True
        else:
            print(f"❌ Recent activity failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Recent activity error: {e}")
        return False

def main():
    """Main test function"""
    print("🚀 DataKru Lineage Integration Test")
    print("=" * 50)
    
    # Test Marquez infrastructure
    marquez_connected = test_marquez_connection()
    ui_accessible = test_marquez_ui()
    
    if not marquez_connected:
        print("\n❌ Marquez API is not accessible. Please check:")
        print("   - Marquez containers are running")
        print("   - Port 5000 is accessible")
        print("   - Check container logs: docker logs marquez-api")
        return
    
    # Test DataKru lineage API
    lineage_healthy = test_lineage_api_health()
    
    if not lineage_healthy:
        print("\n❌ Lineage API is not healthy. Please check:")
        print("   - DataKru app is running")
        print("   - Lineage router is properly registered")
        print("   - Marquez client configuration")
        return
    
    # Test lineage tracking functionality
    tracking_works = test_lineage_tracking()
    
    # Test lineage search and activity
    search_works = test_data_lineage_search()
    activity_works = test_recent_activity()
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary:")
    print(f"   Marquez API: {'✅' if marquez_connected else '❌'}")
    print(f"   Marquez UI: {'✅' if ui_accessible else '❌'}")
    print(f"   Lineage API: {'✅' if lineage_healthy else '❌'}")
    print(f"   Tracking: {'✅' if tracking_works else '❌'}")
    print(f"   Search: {'✅' if search_works else '❌'}")
    print(f"   Activity: {'✅' if activity_works else '❌'}")
    
    if all([marquez_connected, lineage_healthy, tracking_works]):
        print("\n🎉 Lineage integration is working!")
        print(f"   📱 Marquez UI: {MARQUEZ_UI_URL}")
        print(f"   🔌 Marquez API: {MARQUEZ_API_URL}")
        print("\n💡 Next steps:")
        print("   1. Upload a file through DataKru ingestion")
        print("   2. Run quality checks, standardization, or transformations")
        print("   3. Check Marquez UI for lineage graphs")
        print("   4. Use lineage search to find data relationships")
    else:
        print("\n⚠️  Some tests failed. Check the logs above for details.")

if __name__ == "__main__":
    main()
