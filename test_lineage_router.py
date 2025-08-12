#!/usr/bin/env python3
"""
Test script to verify lineage router is working
"""

import requests
import json

def test_lineage_health():
    """Test lineage health endpoint"""
    print("🧪 Testing lineage health endpoint...")
    
    try:
        response = requests.get("http://datakru.com/api/lineage/health")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ Lineage health endpoint is working!")
            return True
        else:
            print("❌ Lineage health endpoint failed")
            return False
            
    except Exception as e:
        print(f"❌ Error testing lineage health: {e}")
        return False

def test_lineage_search():
    """Test lineage search endpoint"""
    print("🧪 Testing lineage search endpoint...")
    
    try:
        response = requests.get("http://datakru.com/api/lineage/search?file_name=test.csv")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ Lineage search endpoint is working!")
            return True
        else:
            print("❌ Lineage search endpoint failed")
            return False
            
    except Exception as e:
        print(f"❌ Error testing lineage search: {e}")
        return False

def test_marquez_ui_url():
    """Test Marquez UI URL endpoint"""
    print("🧪 Testing Marquez UI URL endpoint...")
    
    try:
        response = requests.get("http://datakru.com/api/lineage/marquez-ui")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Marquez UI URL: {data.get('marquez_ui_url')}")
            return True
        else:
            print("❌ Marquez UI URL endpoint failed")
            return False
            
    except Exception as e:
        print(f"❌ Error testing Marquez UI URL: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Testing Lineage Router")
    print("=" * 40)
    
    tests = [
        ("Lineage Health", test_lineage_health),
        ("Lineage Search", test_lineage_search),
        ("Marquez UI URL", test_marquez_ui_url)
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
    print("\n" + "=" * 40)
    print("📊 Test Results Summary")
    print("=" * 40)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Lineage router is working correctly.")
    else:
        print("⚠️  Some tests failed. Check the logs above for details.")

if __name__ == "__main__":
    main() 