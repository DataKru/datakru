#!/usr/bin/env python3
"""
Test script to check what the current server is actually returning
"""

import requests
import json

def test_current_server_response():
    """Test what the current server is actually returning"""
    print("=== Testing Current Server Response ===")
    
    # Test the EDA API endpoint
    url = "http://datakru.com/api/eda/run-eda"
    data = {
        "file_path": "uploads/exped.csv",
        "analysis_types": ["basic", "univariate"],
        "target_column": None
    }
    
    try:
        print("Sending request to:", url)
        print("Request data:", json.dumps(data, indent=2))
        
        response = requests.post(url, json=data)
        print(f"Status code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ Server Response:")
            print(json.dumps(result, indent=2))
            
            # Check specific fields
            print(f"\nField Analysis:")
            print(f"  success: {result.get('success')}")
            print(f"  message: {result.get('message')}")
            print(f"  download_file: {result.get('download_file')}")
            print(f"  html_report: {result.get('html_report')}")
            print(f"  html_report_path: {result.get('html_report_path')}")
            print(f"  results keys: {list(result.get('results', {}).keys())}")
            
        else:
            print(f"❌ Error response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

def test_auto_eda_response():
    """Test the auto EDA endpoint"""
    print("\n=== Testing Auto EDA Response ===")
    
    url = "http://datakru.com/api/eda/run-auto-eda"
    data = {
        "file_path": "uploads/exped.csv",
        "target_column": None
    }
    
    try:
        print("Sending request to:", url)
        print("Request data:", json.dumps(data, indent=2))
        
        response = requests.post(url, json=data)
        print(f"Status code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ Server Response:")
            print(json.dumps(result, indent=2))
            
            # Check specific fields
            print(f"\nField Analysis:")
            print(f"  success: {result.get('success')}")
            print(f"  message: {result.get('message')}")
            print(f"  download_file: {result.get('download_file')}")
            print(f"  html_report: {result.get('html_report')}")
            print(f"  html_report_path: {result.get('html_report_path')}")
            print(f"  results keys: {list(result.get('results', {}).keys())}")
            
        else:
            print(f"❌ Error response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_current_server_response()
    test_auto_eda_response() 