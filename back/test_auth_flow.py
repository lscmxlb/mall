#!/usr/bin/env python3
"""
Test authentication flow with actual HTTP requests
"""

import requests
import json

def test_auth_flow():
    base_url = "http://localhost:8080"
    
    # Test 1: Unauthenticated access to API
    print("Test 1: Unauthenticated API access")
    response = requests.get(f"{base_url}/api/users/")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
    
    # Test 2: Login
    print("\nTest 2: User login")
    login_data = {
        'username': 'admin',
        'password': 'admin123'
    }
    session = requests.Session()
    login_response = session.post(f"{base_url}/login/", data=login_data)
    print(f"Login status: {login_response.status_code}")
    print(f"Session cookies: {session.cookies}")
    
    # Test 3: Authenticated API access
    print("\nTest 3: Authenticated API access")
    api_response = session.get(f"{base_url}/api/users/")
    print(f"API status: {api_response.status_code}")
    if api_response.status_code == 200:
        print("✅ Authentication working!")
    else:
        print(f"❌ Authentication failed: {api_response.text}")

if __name__ == '__main__':
    test_auth_flow()