#!/usr/bin/env python3
"""
Test script to check HTML report generation and download functionality
"""

import os
import sys
import requests
import json

# Add the app directory to the path
sys.path.append('app')

from app.utils.eda_analysis import generate_eda_report
import pandas as pd

def test_html_report_generation():
    """Test HTML report generation"""
    print("Testing HTML report generation...")
    
    # Create a sample dataframe
    data = {
        'A': [1, 2, 3, 4, 5],
        'B': [10, 20, 30, 40, 50],
        'C': ['a', 'b', 'c', 'd', 'e']
    }
    df = pd.DataFrame(data)
    
    # Test HTML report generation
    try:
        report_file, report_path = generate_eda_report(df, ['basic', 'univariate'])
        print(f"✅ HTML report generated successfully!")
        print(f"   Report file: {report_file}")
        print(f"   Report path: {report_path}")
        print(f"   File exists: {os.path.exists(report_path)}")
        
        if os.path.exists(report_path):
            file_size = os.path.getsize(report_path)
            print(f"   File size: {file_size} bytes")
            
            # Read first few lines to check content
            with open(report_path, 'r') as f:
                first_lines = f.readlines()[:5]
                print(f"   First few lines: {first_lines}")
        
        return report_file, report_path
    except Exception as e:
        print(f"❌ Error generating HTML report: {e}")
        return None, None

def test_download_endpoint(filename):
    """Test the download endpoint"""
    print(f"\nTesting download endpoint for: {filename}")
    
    try:
        # Test the download endpoint
        url = f"http://localhost:8000/api/eda/download-html-report/{filename}"
        response = requests.get(url)
        
        print(f"   Status code: {response.status_code}")
        print(f"   Content type: {response.headers.get('content-type')}")
        print(f"   Content length: {len(response.content)} bytes")
        
        if response.status_code == 200:
            print("✅ Download endpoint working!")
        else:
            print(f"❌ Download endpoint failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Error testing download endpoint: {e}")

def test_api_response():
    """Test the API response structure"""
    print("\nTesting API response structure...")
    
    try:
        # Test the EDA API endpoint
        url = "http://localhost:8000/api/eda/run-eda"
        data = {
            "file_path": "uploads/test.csv",  # You'll need to create this file
            "analysis_types": ["basic", "univariate"],
            "target_column": None
        }
        
        response = requests.post(url, json=data)
        print(f"   Status code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ API response structure:")
            print(f"   Success: {result.get('success')}")
            print(f"   Message: {result.get('message')}")
            print(f"   HTML report: {result.get('html_report')}")
            print(f"   HTML report path: {result.get('html_report_path')}")
            print(f"   Download file: {result.get('download_file')}")
        else:
            print(f"❌ API request failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Error testing API response: {e}")

if __name__ == "__main__":
    print("=== HTML Report Download Test ===\n")
    
    # Test 1: HTML report generation
    report_file, report_path = test_html_report_generation()
    
    # Test 2: Download endpoint (if report was generated)
    if report_file:
        test_download_endpoint(report_file)
    
    # Test 3: API response structure
    test_api_response()
    
    print("\n=== Test Complete ===") 