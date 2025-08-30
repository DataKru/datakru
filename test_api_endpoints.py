#!/usr/bin/env python3
"""
Test Marquez API Endpoints
This script tests the exact API endpoints to identify any mismatches
"""

import requests
import json

def test_marquez_api():
    """Test Marquez API endpoints"""
    base_url = "http://206.189.130.253:5000"
    
    print("🧪 TESTING MARQUEZ API ENDPOINTS")
    print("=================================")
    
    # Test 1: Basic connectivity
    print("\n1️⃣ Testing basic connectivity...")
    try:
        response = requests.get(f"{base_url}/api/v1/namespaces")
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}...")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 2: Test namespace creation
    print("\n2️⃣ Testing namespace creation...")
    try:
        test_namespace = "test_api_namespace"
        data = {
            "name": test_namespace,
            "ownerName": "test_user",
            "description": "Test namespace for API testing"
        }
        response = requests.post(f"{base_url}/api/v1/namespaces/{test_namespace}", json=data)
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}...")
        
        if response.status_code == 200:
            print("   ✅ Namespace created successfully!")
        else:
            print(f"   ❌ Namespace creation failed: {response.status_code}")
            
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 3: Test dataset creation
    print("\n3️⃣ Testing dataset creation...")
    try:
        test_dataset = "test_api_dataset"
        data = {
            "name": test_dataset,
            "type": "DB_TABLE",
            "physicalName": test_dataset,
            "description": "Test dataset for API testing",
            "fields": [{"name": "test_column", "type": "string"}]
        }
        response = requests.post(f"{base_url}/api/v1/namespaces/{test_namespace}/datasets/{test_dataset}", json=data)
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}...")
        
        if response.status_code == 200:
            print("   ✅ Dataset created successfully!")
        else:
            print(f"   ❌ Dataset creation failed: {response.status_code}")
            
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 4: Test job creation
    print("\n4️⃣ Testing job creation...")
    try:
        test_job = "test_api_job"
        data = {
            "name": test_job,
            "type": "BATCH",
            "description": "Test job for API testing",
            "inputs": [f"dataset:{test_namespace}:{test_dataset}"],
            "outputs": [f"dataset:{test_namespace}:{test_dataset}"]
        }
        response = requests.post(f"{base_url}/api/v1/namespaces/{test_namespace}/jobs/{test_job}", json=data)
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}...")
        
        if response.status_code == 200:
            print("   ✅ Job created successfully!")
        else:
            print(f"   ❌ Job creation failed: {response.status_code}")
            
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 5: Check what namespaces exist
    print("\n5️⃣ Checking existing namespaces...")
    try:
        response = requests.get(f"{base_url}/api/v1/namespaces")
        if response.status_code == 200:
            namespaces = response.json()
            print(f"   Namespaces: {json.dumps(namespaces, indent=2)}")
        else:
            print(f"   Failed to get namespaces: {response.status_code}")
    except Exception as e:
        print(f"   Error: {e}")
    
    print("\n🎯 API TESTING COMPLETE!")
    print("=========================")
    print("Check the results above to identify any API endpoint issues.")

if __name__ == "__main__":
    test_marquez_api()
