#!/usr/bin/env python3
import os
import sys
import django
from django.conf import settings

# Add the project directory to Python path
sys.path.insert(0, '/root/.openclaw/workspace/code/django')

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()

# Create test client
client = Client()

# Create test user if not exists
username = 'debuguser'
try:
    user = User.objects.get(username=username)
except User.DoesNotExist:
    user = User.objects.create_user(
        username=username,
        password='testpass123',
        email='debug@example.com'
    )

# Log in
logged_in = client.login(username=username, password='testpass123')
print(f"Login successful: {logged_in}")

# Test workflow API endpoint
try:
    response = client.get('/api/workflow/processes/')
    print(f"Workflow API response status: {response.status_code}")
    print(f"Workflow API response content: {response.content[:200]}")
except Exception as e:
    print(f"Workflow API error: {e}")
    import traceback
    traceback.print_exc()

# Test data visualization API endpoint
try:
    response = client.get('/api/data-visualization/dashboards/')
    print(f"Data viz API response status: {response.status_code}")
    print(f"Data viz API response content: {response.content[:200]}")
except Exception as e:
    print(f"Data viz API error: {e}")
    import traceback
    traceback.print_exc()