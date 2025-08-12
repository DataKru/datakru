#!/usr/bin/env python3
"""
Test script for Marquez integration with DataKru
"""

import requests
import json
import time
from datetime import datetime

def test_marquez_api():
    """Test Marquez API connectivity"""
    print("🧪 Testing Marquez API connectivity...")
    
    try:
        # Test basic connectivity
        response = requests.get("http://localhost:5000/api/v1/namespaces")
        if response.status_code == 200:
            print("✅ Marquez API is accessible")
            return True
        else:
            print(f"❌ Marquez API returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to Marquez API. Is it running?")
        return False
    except Exception as e:
        print(f"❌ Error testing Marquez API: {e}")
        return False

def test_marquez_web_ui():
    """Test Marquez Web UI connectivity"""
    print("🧪 Testing Marquez Web UI connectivity...")
    
    try:
        response = requests.get("http://localhost:3000")
        if response.status_code == 200:
            print("✅ Marquez Web UI is accessible")
            return True
        else:
            print(f"❌ Marquez Web UI returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to Marquez Web UI. Is it running?")
        return False
    except Exception as e:
        print(f"❌ Error testing Marquez Web UI: {e}")
        return False

def test_datakru_lineage_api():
    """Test DataKru lineage API"""
    print("🧪 Testing DataKru lineage API...")
    
    try:
        response = requests.get("http://localhost:8000/api/lineage/health")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ DataKru lineage API is healthy: {data}")
            return True
        else:
            print(f"❌ DataKru lineage API returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to DataKru lineage API. Is the app running?")
        return False
    except Exception as e:
        print(f"❌ Error testing DataKru lineage API: {e}")
        return False

def test_lineage_tracking():
    """Test lineage tracking functionality"""
    print("🧪 Testing lineage tracking...")
    
    try:
        # Test tracking data ingestion
        test_data = {
            "file_name": "test_data.csv",
            "file_size": 1024,
            "columns": json.dumps(["col1", "col2", "col3"]),
            "row_count": 100
        }
        
        response = requests.post(
            "http://localhost:8000/api/lineage/track-ingestion",
            data=test_data
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Lineage tracking started: {data}")
            return True
        else:
            print(f"❌ Lineage tracking failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error testing lineage tracking: {e}")
        return False

def create_test_namespace():
    """Create a test namespace in Marquez"""
    print("🧪 Creating test namespace...")
    
    try:
        namespace_data = {
            "name": "datakru-test",
            "ownerName": "datakru-admin",
            "description": "Test namespace for DataKru integration"
        }
        
        response = requests.post(
            "http://localhost:5000/api/v1/namespaces/datakru-test",
            json=namespace_data
        )
        
        if response.status_code in [200, 201]:
            print("✅ Test namespace created successfully")
            return True
        else:
            print(f"❌ Failed to create test namespace: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error creating test namespace: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Starting Marquez Integration Tests")
    print("=" * 50)
    
    tests = [
        ("Marquez API", test_marquez_api),
        ("Marquez Web UI", test_marquez_web_ui),
        ("DataKru Lineage API", test_datakru_lineage_api),
        ("Test Namespace", create_test_namespace),
        ("Lineage Tracking", test_lineage_tracking)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n📋 Running {test_name} test...")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} test failed with exception: {e}")
            results.append((test_name, False))
    
    # Print summary
    print("\n" + "=" * 50)
    print("📊 Test Results Summary")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Marquez integration is working correctly.")
    else:
        print("⚠️  Some tests failed. Check the logs above for details.")
    
    # Print next steps
    print("\n📋 Next Steps:")
    print("1. Access Marquez Web UI: http://localhost:3000")
    print("2. Access DataKru Lineage: http://localhost:8000/tools/lineage")
    print("3. Check Marquez API: http://localhost:5000/api/v1/namespaces")
    print("4. View DataKru dashboard: http://localhost:8000/auth/dashboard")

if __name__ == "__main__":
    main() 