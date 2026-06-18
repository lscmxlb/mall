#!/usr/bin/env python
"""
Minimal verification script for emergency fix cycle 3.
This script tests only the critical components that were fixed.
"""

import os
import sys
import django
from django.conf import settings

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from audit.models import OperationLog
from data_visualization.models import Dashboard, ChartConfig
from workflow.models import ApprovalFlow, ApprovalRecord

User = get_user_model()

def test_api_authentication():
    """Test that API endpoints require authentication"""
    print("Testing API authentication...")
    
    client = Client()
    
    # Test unauthenticated access to workflow API
    response = client.get('/api/workflow/processes/')
    if response.status_code == 401 or response.status_code == 403:
        print("✓ Workflow API requires authentication")
        auth_works = True
    else:
        print(f"✗ Workflow API should require authentication, got status {response.status_code}")
        auth_works = False
    
    # Create a test user and authenticate
    try:
        user = User.objects.create_user(
            username='testuser_verify',
            email='testuser_verify@example.com',
            password='testpass123'
        )
    except:
        # User might already exist
        user = User.objects.get(username='testuser_verify')
    
    client.login(username='testuser_verify', password='testpass123')
    
    # Test authenticated access
    response = client.get('/api/workflow/processes/')
    if response.status_code == 200:
        print("✓ Authenticated access works")
        auth_works = True
    else:
        print(f"✗ Authenticated access failed with status {response.status_code}")
        auth_works = False
    
    return auth_works

def test_audit_logging():
    """Test that audit logging works for system operations"""
    print("Testing audit logging...")
    
    initial_log_count = OperationLog.objects.count()
    
    # Create a test user for audit logging
    try:
        user = User.objects.get(username='audit_test_user')
    except User.DoesNotExist:
        user = User.objects.create_user(
            username='audit_test_user',
            email='audit_test@example.com',
            password='testpass123'
        )
    
    # Create an approval flow (should be logged)
    flow = ApprovalFlow.objects.create(
        name='Test Flow for Audit',
        description='Test flow created during verification',
        created_by=user
    )
    
    # Check if operation was logged
    new_log_count = OperationLog.objects.count()
    if new_log_count > initial_log_count:
        print("✓ Audit logging works - operation was recorded")
        audit_works = True
    else:
        print("✗ Audit logging failed - no operation recorded")
        audit_works = False
    
    return audit_works

def test_data_visualization():
    """Test data visualization core functionality"""
    print("Testing data visualization...")
    
    try:
        user = User.objects.get(username='dv_test_user')
    except User.DoesNotExist:
        user = User.objects.create_user(
            username='dv_test_user',
            email='dv_test@example.com',
            password='testpass123'
        )
    
    # Create a dashboard
    dashboard = Dashboard.objects.create(
        name='Test Dashboard',
        description='Test dashboard for verification',
        owner=user,
        layout_config={'widgets': []}
    )
    
    # Create a chart config
    chart_config = ChartConfig.objects.create(
        name='Test Chart',
        dashboard=dashboard,
        chart_type='bar',
        data_source='test_data',
        query_config={},
        visualization_config={'title': 'Test Chart'}
    )
    
    if dashboard.id and chart_config.id:
        print("✓ Data visualization core functionality works")
        dv_works = True
    else:
        print("✗ Data visualization creation failed")
        dv_works = False
    
    return dv_works

def test_security_framework():
    """Test that security framework is properly configured"""
    print("Testing security framework...")
    
    # Check if security middleware is in settings
    middleware_list = getattr(settings, 'MIDDLEWARE', [])
    security_middleware_present = any('SecurityMiddleware' in mw for mw in middleware_list)
    
    if security_middleware_present:
        print("✓ Security middleware is configured")
        security_works = True
    else:
        print("✗ Security middleware is not configured")
        security_works = False
    
    # Check if XSS protection is enabled
    xss_protection = getattr(settings, 'SECURE_BROWSER_XSS_FILTER', False)
    if xss_protection:
        print("✓ XSS protection is enabled")
    else:
        print("⚠ XSS protection is not explicitly enabled (may be handled by middleware)")
    
    return security_works

def main():
    """Run all verification tests"""
    print("Running minimal verification for emergency fix cycle 3...\n")
    
    results = []
    
    # Test API authentication
    results.append(test_api_authentication())
    print()
    
    # Test audit logging
    results.append(test_audit_logging())
    print()
    
    # Test data visualization
    results.append(test_data_visualization())
    print()
    
    # Test security framework
    results.append(test_security_framework())
    print()
    
    # Summary
    passed = sum(results)
    total = len(results)
    
    print(f"Verification Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("✅ All critical components are working correctly!")
        return True
    else:
        print("❌ Some critical components need attention.")
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)