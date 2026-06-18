#!/usr/bin/env python3
"""
Proper authentication test with CSRF token handling
"""

import requests
from bs4 import BeautifulSoup

# Create session
session = requests.Session()

# Get login page to extract CSRF token
login_url = 'http://localhost:8080/auth/login/'
login_page = session.get(login_url)
print(f"Login page status: {login_page.status_code}")

# Parse CSRF token
soup = BeautifulSoup(login_page.text, 'html.parser')
csrf_token = soup.find('input', {'name': 'csrfmiddlewaretoken'})['value']
print(f"CSRF token: {csrf_token[:20]}...")

# Perform login
login_data = {
    'username': 'admin',
    'password': 'admin123',
    'csrfmiddlewaretoken': csrf_token,
    'next': ''
}

login_response = session.post(login_url, data=login_data)
print(f"Login response status: {login_response.status_code}")
print(f"Session cookies: {session.cookies}")

# Test authenticated API access
api_url = 'http://localhost:8080/api/users/'
api_response = session.get(api_url)
print(f"API response status: {api_response.status_code}")
print(f"API response: {api_response.text[:200]}...")

if api_response.status_code == 200:
    print("✅ Authentication successful!")
else:
    print("❌ Authentication failed")