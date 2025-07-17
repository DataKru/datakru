#!/usr/bin/env python3
"""
Test script for authentication flow
"""

import requests

BASE_URL = "http://localhost:8000"

def test_auth_flow():
    print("🧪 Testing Authentication Flow")
    print("=" * 40)
    
    # Test 1: Access login page
    print("1. Testing login page access...")
    response = requests.get(f"{BASE_URL}/auth/login")
    if response.status_code == 200:
        print("   ✅ Login page accessible")
    else:
        print(f"   ❌ Login page failed: {response.status_code}")
        return
    
    # Test 2: Access dashboard without login (should redirect)
    print("2. Testing dashboard access without login...")
    response = requests.get(f"{BASE_URL}/auth/dashboard", allow_redirects=False)
    if response.status_code == 302:
        print("   ✅ Dashboard properly redirects when not logged in")
    else:
        print(f"   ❌ Dashboard didn't redirect: {response.status_code}")
    
    # Test 3: Try to login with existing user
    print("3. Testing login with existing user...")
    session = requests.Session()
    
    # Get login page first (to get any CSRF tokens if needed)
    login_page = session.get(f"{BASE_URL}/auth/login")
    
    # Try login with admin user
    login_data = {
        "username": "admin",
        "password": "secret"
    }
    
    response = session.post(f"{BASE_URL}/auth/login", data=login_data, allow_redirects=False)
    
    if response.status_code == 302:
        print("   ✅ Login successful (redirected)")
        redirect_location = response.headers.get('location', '')
        print(f"   📍 Redirected to: {redirect_location}")
        
        # Test 4: Access dashboard after login
        print("4. Testing dashboard access after login...")
        dashboard_response = session.get(f"{BASE_URL}/auth/dashboard")
        
        if dashboard_response.status_code == 200:
            print("   ✅ Dashboard accessible after login")
            if "Welcome back" in dashboard_response.text:
                print("   ✅ Dashboard shows welcome message")
            else:
                print("   ⚠️  Dashboard loaded but content might be incorrect")
        else:
            print(f"   ❌ Dashboard access failed: {dashboard_response.status_code}")
    else:
        print(f"   ❌ Login failed: {response.status_code}")
        print(f"   Response: {response.text[:200]}...")
    
    print("\n" + "=" * 40)
    print("🔗 Manual Testing:")
    print("   1. Open: http://localhost:8000")
    print("   2. Click 'Login' button")
    print("   3. Use: admin / secret")
    print("   4. Should redirect to dashboard")
    print("   5. Dashboard should show user info")

if __name__ == "__main__":
    test_auth_flow() 