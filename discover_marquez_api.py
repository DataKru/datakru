#!/usr/bin/env python3
"""
Discover Marquez API Endpoints
This script discovers the correct API endpoints for the user's Marquez version
"""

import requests
import json

def discover_marquez_api():
    """Discover Marquez API endpoints"""
    base_url = "http://206.189.130.253:5000"
    
    print("🔍 DISCOVERING MARQUEZ API ENDPOINTS")
    print("=====================================")
    
    # Test 1: Check what endpoints are available
    print("\n1️⃣ Testing common API endpoints...")
    
    endpoints_to_test = [
        "/api/v1/namespaces",
        "/api/v1/namespaces/default",
        "/api/v1/namespaces/default/datasets",
        "/api/v1/namespaces/default/jobs",
        "/api/v1/namespaces/default/runs",
        "/api/v1/datasets",
        "/api/v1/jobs",
        "/api/v1/runs",
        "/api/namespaces",
        "/api/datasets",
        "/api/jobs",
        "/api/runs",
        "/namespaces",
        "/datasets",
        "/jobs",
        "/runs"
    ]
    
    working_endpoints = []
    
    for endpoint in endpoints_to_test:
        try:
            response = requests.get(f"{base_url}{endpoint}")
            print(f"   {endpoint}: {response.status_code}")
            if response.status_code == 200:
                working_endpoints.append(endpoint)
                print(f"      ✅ Working! Response: {response.text[:100]}...")
            elif response.status_code == 404:
                print(f"      ❌ Not found")
            else:
                print(f"      ⚠️  Status: {response.status_code}")
        except Exception as e:
            print(f"   {endpoint}: Error - {e}")
    
    # Test 2: Check what HTTP methods are supported
    print("\n2️⃣ Testing HTTP methods for working endpoints...")
    
    if working_endpoints:
        test_endpoint = working_endpoints[0]
        print(f"   Testing methods for: {test_endpoint}")
        
        methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]
        for method in methods:
            try:
                if method == "GET":
                    response = requests.get(f"{base_url}{test_endpoint}")
                elif method == "POST":
                    response = requests.post(f"{base_url}{test_endpoint}")
                elif method == "PUT":
                    response = requests.put(f"{base_url}{test_endpoint}")
                elif method == "DELETE":
                    response = requests.delete(f"{base_url}{test_endpoint}")
                elif method == "PATCH":
                    response = requests.patch(f"{base_url}{test_endpoint}")
                
                print(f"      {method}: {response.status_code}")
            except Exception as e:
                print(f"      {method}: Error - {e}")
    
    # Test 3: Check if there's a different API version
    print("\n3️⃣ Checking for different API versions...")
    
    api_versions = ["/api/v1", "/api/v2", "/api/v3", "/api", ""]
    for version in api_versions:
        try:
            response = requests.get(f"{base_url}{version}/namespaces")
            print(f"   {version}/namespaces: {response.status_code}")
            if response.status_code == 200:
                print(f"      ✅ Found working API version: {version}")
        except Exception as e:
            print(f"   {version}/namespaces: Error - {e}")
    
    # Test 4: Check for OpenLineage endpoints
    print("\n4️⃣ Checking for OpenLineage endpoints...")
    
    openlineage_endpoints = [
        "/api/v1/lineage",
        "/api/lineage",
        "/lineage",
        "/openlineage"
    ]
    
    for endpoint in openlineage_endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}")
            print(f"   {endpoint}: {response.status_code}")
            if response.status_code == 200:
                print(f"      ✅ OpenLineage endpoint found!")
        except Exception as e:
            print(f"   {endpoint}: Error - {e}")
    
    # Test 5: Check Marquez version info
    print("\n5️⃣ Checking Marquez version...")
    
    try:
        response = requests.get(f"{base_url}/api/v1/info")
        if response.status_code == 200:
            print(f"   Version info: {response.text}")
        else:
            print(f"   No version info endpoint found")
    except Exception as e:
        print(f"   Version check error: {e}")
    
    print("\n🎯 DISCOVERY COMPLETE!")
    print("=======================")
    print(f"Working endpoints found: {len(working_endpoints)}")
    print("Use the working endpoints to understand the correct API structure.")

if __name__ == "__main__":
    discover_marquez_api()
