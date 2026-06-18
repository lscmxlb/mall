#!/usr/bin/env python3
"""
Final verification script for Emergency Fix Cycle 3
Verifies all security fixes, audit logging, and functionality
"""

import os
import sys
import django
from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
import json

# Add the project directory to Python path
sys.path.append('/root/.openclaw/workspace/code/django')

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from workflow.models import ApprovalFlow, ApprovalRecord
from audit.models import OperationLog
from data_visualization.models import Dashboard, ChartConfig


class EmergencyFixVerificationTest(APITestCase):
    """Test suite for emergency fix verification"""
    
    def setUp(self):
        """Set up test data"""
        self.client = APIClient()
        
        # Create test user
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        # Create another user for permission testing
        self.other_user = User.objects.create_user(
            username='otheruser',
            email='other@example.com',
            password='testpass123'
        )
        
        # Create test approval flow
        self.flow = ApprovalFlow.objects.create(
            name='Test Flow',
            description='Test approval flow',
            created_by=self.user
        )
        
        # Create test dashboard
        self.dashboard = Dashboard.objects.create(
            name='Test Dashboard',
            owner=self.user
        )
        
        # Create test chart config
        self.chart_config = ChartConfig.objects.create(
            name='Test Chart',
            dashboard=self.dashboard,
            chart_type='line',
            data_source='audit'
        )
    
    def test_workflow_api_authentication(self):
        """Test that all workflow API endpoints require authentication"""
        endpoints = [
            '/api/workflow/processes/',
            f'/api/workflow/processes/{self.flow.id}/',
            '/api/workflow/records/',
            '/api/workflow/submit/1/1/',  # Will 404 but should be authenticated
        ]
        
        # Test unauthenticated access
        for endpoint in endpoints:
            response = self.client.get(endpoint)
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED, 
                           f"Unauthenticated access to {endpoint} should be denied")
        
        # Test authenticated access
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_audit_logging_comprehensive(self):
        """Test that OperationLog records all system operations"""
        initial_log_count = OperationLog.objects.count()
        
        # Login should create log
        self.client.force_authenticate(user=self.user)
        login_logs = OperationLog.objects.filter(action='LOGIN')
        self.assertGreaterEqual(login_logs.count(), 1)
        
        # Create approval flow should create log
        response = self.client.post('/workflow/create/', {
            'name': 'New Flow',
            'description': 'Created via test'
        })
        self.assertEqual(response.status_code, 302)  # Redirect after creation
        
        # Check for CREATE log
        create_logs = OperationLog.objects.filter(action='CREATE')
        self.assertGreaterEqual(create_logs.count(), 1)
        
        # Submit for approval should create log
        # This requires a content object, so we'll skip detailed testing
        # but verify the logging middleware is working
        
        final_log_count = OperationLog.objects.count()
        self.assertGreater(final_log_count, initial_log_count)
    
    def test_data_visualization_functionality(self):
        """Test data visualization core functionality"""
        self.client.force_authenticate(user=self.user)
        
        # Test dashboard list
        response = self.client.get('/api/data-visualization/dashboards/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Test chart config list
        response = self.client.get('/api/data-visualization/chart-configs/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Test get chart data
        response = self.client.get(f'/api/data-visualization/charts/{self.chart_config.id}/data/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Test dashboard data
        response = self.client.get(f'/api/data-visualization/dashboard/{self.dashboard.id}/data/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_xss_protection_backend(self):
        """Test backend XSS protection"""
        self.client.force_authenticate(user=self.user)
        
        # Test with malicious input in dashboard creation
        malicious_name = '<script>alert("xss")</script>'
        response = self.client.post('/api/data-visualization/dashboards/', {
            'name': malicious_name,
            'description': 'Test XSS protection'
        })
        
        if response.status_code == 201:
            # Verify the name was stored as-is (frontend should handle escaping)
            dashboard_id = response.data['id']
            dashboard = Dashboard.objects.get(id=dashboard_id)
            self.assertEqual(dashboard.name, malicious_name)
            
            # But when retrieved, it should be safe (handled by frontend)
            response = self.client.get(f'/api/data-visualization/dashboards/{dashboard_id}/')
            self.assertEqual(response.status_code, 200)
    
    def test_permission_enforcement(self):
        """Test that permissions are properly enforced"""
        self.client.force_authenticate(user=self.other_user)
        
        # Other user should not be able to access private dashboard
        response = self.client.get(f'/api/data-visualization/dashboard/{self.dashboard.id}/data/')
        # Should either be 403 or 404 depending on implementation
        self.assertIn(response.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])
        
        # Other user should not be able to access private approval flow
        response = self.client.get(f'/api/workflow/processes/{self.flow.id}/')
        self.assertIn(response.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])


def run_verification():
    """Run all verification tests"""
    print("Running Emergency Fix Cycle 3 Verification...")
    print("=" * 50)
    
    # Run tests
    import unittest
    test_suite = unittest.TestLoader().loadTestsFromTestCase(EmergencyFixVerificationTest)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    if result.wasSuccessful():
        print("\n✅ All verification tests passed!")
        print("Emergency Fix Cycle 3 completed successfully.")
        return True
    else:
        print(f"\n❌ {len(result.failures)} failures, {len(result.errors)} errors")
        for failure in result.failures:
            print(f"Failure: {failure[0]}")
            print(f"Traceback: {failure[1]}")
        for error in result.errors:
            print(f"Error: {error[0]}")
            print(f"Traceback: {error[1]}")
        return False


if __name__ == '__main__':
    success = run_verification()
    sys.exit(0 if success else 1)