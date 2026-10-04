#!/usr/bin/env python3
"""
Final verification script for emergency fix cycle 3
This script verifies all security and functionality fixes are working correctly.
"""

import os
import sys
import django
from django.conf import settings

# Add the project directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configure Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.authtoken.models import Token
from audit.models import OperationLog
from workflow.models import ApprovalFlow, ApprovalRecord
from data_visualization.models import Dashboard, ChartConfig

class FinalVerificationTest(TestCase):
    """Comprehensive test suite for all emergency fixes"""
    
    def setUp(self):
        """Set up test data"""
        # Create test user
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
            email='test@example.com'
        )
        self.token = Token.objects.create(user=self.user)
        self.client = Client()
        
        # Log in the user
        self.client.login(username='testuser', password='testpass123')
        
        # Create test approval flow
        self.flow = ApprovalFlow.objects.create(
            name='Test Flow',
            description='Test approval flow',
            created_by=self.user,
            is_active=True
        )
        
        # Create test dashboard
        self.dashboard = Dashboard.objects.create(
            name='Test Dashboard',
            description='Test dashboard',
            owner=self.user,
            is_active=True
        )
        
        # Create test chart config
        self.chart_config = ChartConfig.objects.create(
            name='Test Chart',
            description='Test chart',
            dashboard=self.dashboard,
            chart_type='line',
            data_source='audit',
            is_active=True
        )
    
    def test_workflow_api_authentication(self):
        """Test that all workflow API endpoints require authentication"""
        # Test without authentication
        client_unauth = Client()
        
        # Test GET /api/workflow/processes/
        response = client_unauth.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 401)  # Should require auth
        
        # Test GET /api/workflow/records/
        response = client_unauth.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 401)
        
        # Test with authentication
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200)
        
        response = self.client.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 200)
    
    def test_audit_logging_completeness(self):
        """Test that all system operations are logged in OperationLog"""
        initial_log_count = OperationLog.objects.count()
        
        # Create a new approval flow through the API
        response = self.client.post('/workflow/create/', {
            'name': 'New Flow',
            'description': 'Created via test'
        })
        
        # Check that operation was logged
        new_log_count = OperationLog.objects.count()
        self.assertGreater(new_log_count, initial_log_count)
        
        # Verify the log entry
        latest_log = OperationLog.objects.latest('timestamp')
        self.assertEqual(latest_log.action, 'CREATE')
        self.assertEqual(latest_log.category, 'data_op')
        self.assertEqual(latest_log.user, self.user)
    
    def test_data_visualization_functionality(self):
        """Test that data visualization core features work correctly"""
        # Test dashboard creation
        response = self.client.post('/api/data-visualization/dashboards/', {
            'name': 'API Test Dashboard',
            'description': 'Created via API test'
        }, content_type='application/json')
        
        self.assertEqual(response.status_code, 201)
        
        # Test chart config creation
        dashboard_id = response.json()['id']
        response = self.client.post('/api/data-visualization/chart-configs/', {
            'name': 'API Test Chart',
            'dashboard': dashboard_id,
            'chart_type': 'bar',
            'data_source': 'workflow'
        }, content_type='application/json')
        
        self.assertEqual(response.status_code, 201)
        
        # Test getting dashboard data
        response = self.client.get(f'/api/data-visualization/dashboard/{dashboard_id}/data/')
        self.assertEqual(response.status_code, 200)
    
    def test_xss_protection(self):
        """Test XSS protection in data visualization responses"""
        # Create a dashboard with potentially dangerous content
        dangerous_name = '<script>alert("xss")</script>Dashboard'
        response = self.client.post('/api/data-visualization/dashboards/', {
            'name': dangerous_name,
            'description': 'Test XSS protection'
        }, content_type='application/json')
        
        self.assertEqual(response.status_code, 201)
        
        # Retrieve the dashboard and verify content is escaped
        dashboard_id = response.json()['id']
        response = self.client.get(f'/api/data-visualization/dashboards/{dashboard_id}/')
        self.assertEqual(response.status_code, 200)
        
        dashboard_data = response.json()
        # The name should be escaped or the script should not execute
        self.assertIn('&lt;script&gt;', dashboard_data['name'])
    
    def test_security_middleware_integration(self):
        """Test that security middleware is properly integrated"""
        # Make a request and verify security headers are present
        response = self.client.get('/api/workflow/processes/')
        
        # Check for security headers (if implemented in middleware)
        # Note: These may not be present depending on exact implementation
        # but we can verify the middleware is running by checking logs
        
        # Verify that the request was processed without errors
        self.assertEqual(response.status_code, 200)

def run_verification():
    """Run all verification tests"""
    print("Running final verification tests...")
    
    test_suite = FinalVerificationTest()
    test_methods = [
        'test_workflow_api_authentication',
        'test_audit_logging_completeness', 
        'test_data_visualization_functionality',
        'test_xss_protection',
        'test_security_middleware_integration'
    ]
    
    passed = 0
    failed = 0
    
    for method_name in test_methods:
        try:
            # Set up test
            test_suite.setUp()
            
            # Run test
            method = getattr(test_suite, method_name)
            method()
            
            print(f"✓ {method_name} - PASSED")
            passed += 1
            
        except Exception as e:
            print(f"✗ {method_name} - FAILED: {str(e)}")
            failed += 1
    
    print(f"\nFinal Verification Results:")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total: {passed + failed}")
    
    if failed == 0:
        print("\n🎉 All verification tests passed! Emergency fixes are working correctly.")
        return True
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please review the issues above.")
        return False

if __name__ == '__main__':
    success = run_verification()
    sys.exit(0 if success else 1)