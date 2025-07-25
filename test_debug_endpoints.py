#!/usr/bin/env python3
"""
Test script to debug HTML report generation and download issues
"""

import os
import sys
import json
import requests
from datetime import datetime

# Add the app directory to the path
sys.path.append('app')

from app.utils.eda_analysis import generate_eda_report
import pandas as pd

def test_html_report_generation():
    """Test HTML report generation locally"""
    print("=== Testing HTML Report Generation ===")
    
    # Create a sample dataframe
    data = {
        'A': [1, 2, 3, 4, 5],
        'B': [10, 20, 30, 40, 50],
        'C': ['a', 'b', 'c', 'd', 'e']
    }
    df = pd.DataFrame(data)
    
    try:
        report_file, report_path = generate_eda_report(df, ['basic', 'univariate'])
        print(f"✅ HTML report generated successfully!")
        print(f"   Report file: {report_file}")
        print(f"   Report path: {report_path}")
        print(f"   File exists: {os.path.exists(report_path)}")
        
        if os.path.exists(report_path):
            file_size = os.path.getsize(report_path)
            print(f"   File size: {file_size} bytes")
            
            # Check file permissions
            import stat
            permissions = stat.filemode(os.stat(report_path).st_mode)
            print(f"   File permissions: {permissions}")
            
            # Read first few lines
            with open(report_path, 'r') as f:
                first_lines = f.readlines()[:3]
                print(f"   First few lines: {first_lines}")
        
        return report_file, report_path
    except Exception as e:
        print(f"❌ Error generating HTML report: {e}")
        import traceback
        traceback.print_exc()
        return None, None

def test_server_endpoints(server_url="http://datakru.com"):
    """Test server endpoints"""
    print(f"\n=== Testing Server Endpoints ({server_url}) ===")
    
    # Test 1: List HTML reports
    try:
        print("\n1. Testing list-html-reports endpoint...")
        response = requests.get(f"{server_url}/api/eda/list-html-reports")
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   HTML reports found: {data.get('total_count', 0)}")
            for report in data.get('html_reports', []):
                print(f"   - {report['filename']} ({report['size']} bytes)")
        else:
            print(f"   Error: {response.text}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test 2: Debug paths
    try:
        print("\n2. Testing debug-paths endpoint...")
        response = requests.get(f"{server_url}/api/eda/debug-paths")
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Current directory: {data.get('current_directory')}")
            print(f"   Output directory: {data.get('output_directory')}")
            print(f"   Output exists: {data.get('output_exists')}")
            print(f"   Total HTML files: {data.get('total_html_files', 0)}")
            
            # Show output files
            output_files = data.get('output_files', [])
            if output_files:
                print("   Output files:")
                for file in output_files:
                    print(f"   - {file['filename']} ({file['size']} bytes)")
        else:
            print(f"   Error: {response.text}")
    except Exception as e:
        print(f"   ❌ Error: {e}")

def test_eda_api_response(server_url="http://datakru.com"):
    """Test the EDA API response"""
    print(f"\n=== Testing EDA API Response ({server_url}) ===")
    
    try:
        # Test with a simple request
        data = {
            "file_path": "uploads/exped.csv",  # Use the file you have
            "analysis_types": ["basic", "univariate"],
            "target_column": None
        }
        
        print("Sending EDA analysis request...")
        response = requests.post(f"{server_url}/api/eda/run-eda", json=data)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ API Response:")
            print(f"   Success: {result.get('success')}")
            print(f"   Message: {result.get('message')}")
            print(f"   HTML report: {result.get('html_report')}")
            print(f"   HTML report path: {result.get('html_report_path')}")
            print(f"   Download file: {result.get('download_file')}")
            
            # Check if HTML report exists
            if result.get('html_report'):
                html_filename = result.get('html_report')
                download_url = f"{server_url}/api/eda/download-html-report/{html_filename}"
                print(f"\nTesting download URL: {download_url}")
                
                download_response = requests.get(download_url)
                print(f"Download status: {download_response.status_code}")
                print(f"Download content length: {len(download_response.content)} bytes")
                
                if download_response.status_code == 200:
                    print("✅ HTML report download working!")
                else:
                    print(f"❌ Download failed: {download_response.text}")
        else:
            print(f"❌ API request failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Error testing API: {e}")

if __name__ == "__main__":
    print("=== HTML Report Debug Test ===\n")
    
    # Test 1: Local HTML report generation
    report_file, report_path = test_html_report_generation()
    
    # Test 2: Server endpoints
    test_server_endpoints()
    
    # Test 3: EDA API response
    test_eda_api_response()
    
    print("\n=== Test Complete ===") 