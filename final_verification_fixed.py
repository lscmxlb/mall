#!/usr/bin/env python3
"""
Final Verification Script for Emergency Fix Cycle 3
Tests all critical security and functionality fixes
"""

import os
import sys
import django
from django.conf import settings
from django.test.utils import get_runner
from django.core.management import execute_from_command_line

# Add the project directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse
from audit.models import OperationLog
from workflow.models import ApprovalFlow, ApprovalRecord
from data_visualization.models import Dashboard, ChartConfig
import json

class FinalVerificationTests(TestCase):
    """Comprehensive test suite for all emergency fixes"""
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Create test user (handle duplicates)
        cls.username = 'testuser_final_verification'
        cls.password = 'secure_password_123!'
        try:
            cls.user = User.objects.create_user(
                username=cls.username,
                email='test@example.com',
                password=cls.password
            )
        except:
            cls.user = User.objects.get(username=cls.username)
        
        # Create admin user if needed
        cls.admin_username = 'admin_final_verification'
        try:
            cls.admin = User.objects.create_superuser(
                username=cls.admin_username,
                email='admin@example.com',
                password=cls.password
            )
        except:
            cls.admin = User.objects.get(username=cls.admin_username)
    
    def setUp(self):
        self.client = Client()
        self.client.login(username=self.username, password=self.password)
    
    def test_workflow_api_authentication(self):
        """Test that all workflow API endpoints require authentication"""
        # Test unauthenticated access
        unauth_client = Client()
        
        # Test GET /api/workflow/processes/
        response = unauth_client.get('/api/workflow/processes/')
        self.assertIn(response.status_code, [401, 403], 
                     "Unauthenticated access to processes should be denied")
        
        # Test GET /api/workflow/records/
        response = unauth_client.get('/api/workflow/records/')
        self.assertIn(response.status_code, [401, 403],
                     "Unauthenticated access to records should be denied")
        
        # Test authenticated access
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200,
                        "Authenticated access to processes should work")
        
        response = self.client.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 200,
                        "Authenticated access to records should work")
        
        print("✓ Workflow API authentication test passed")
    
    def test_audit_logging_completeness(self):
        """Test that OperationLog records all system operations"""
        initial_log_count = OperationLog.objects.count()
        
        # Create a test approval flow
        flow = ApprovalFlow.objects.create(
            name='Test Flow',
            description='Test flow for audit logging',
            created_by=self.user
        )
        
        # Check that creation was logged
        new_logs = OperationLog.objects.filter(
            action='CREATE',
            content_type__model='approvalflow'
        ).count()
        self.assertGreater(new_logs, 0, "Approval flow creation should be logged")
        
        # Create a dashboard
        dashboard = Dashboard.objects.create(
            name='Test Dashboard',
            owner=self.user
        )
        
        # Check that dashboard creation was logged
        dashboard_logs = OperationLog.objects.filter(
            action='CREATE',
            content_type__model='dashboard'
        ).count()
        self.assertGreater(dashboard_logs, 0, "Dashboard creation should be logged")
        
        print("✓ Audit logging completeness test passed")
    
    def test_data_visualization_functionality(self):
        """Test core data visualization features"""
        # Create test dashboard
        dashboard = Dashboard.objects.create(
            name='Test Dashboard',
            owner=self.user
        )
        
        # Create test chart config
        chart_config = ChartConfig.objects.create(
            name='Test Chart',
            dashboard=dashboard,
            chart_type='line',
            data_source='audit',
            query_config={'time_range': 'last_7_days'}
        )
        
        # Test API endpoints
        response = self.client.get(f'/api/data-visualization/dashboards/{dashboard.id}/')
        self.assertEqual(response.status_code, 200, "Dashboard detail should be accessible")
        
        response = self.client.get(f'/api/data-visualization/chart-configs/{chart_config.id}/')
        self.assertEqual(response.status_code, 200, "Chart config detail should be accessible")
        
        print("✓ Data visualization functionality test passed")
    
    def test_xss_protection(self):
        """Test XSS protection in API responses"""
        # Create dashboard with potentially dangerous content
        dangerous_name = '<script>alert("xss")</script>'
        dashboard = Dashboard.objects.create(
            name=dangerous_name,
            owner=self.user
        )
        
        # Test API response - should be escaped
        response = self.client.get(f'/api/data-visualization/dashboards/{dashboard.id}/')
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertNotIn('<script>', data['name'],
                        "XSS content should be escaped in API responses")
        self.assertIn('&lt;script&gt;', data['name'],
                     "XSS content should be HTML-escaped")
        
        print("✓ XSS protection test passed")
    
    def test_security_middleware_integration(self):
        """Test security middleware integration"""
        # Test that security headers are present
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200)
        
        # Check for security headers
        self.assertIn('X-Content-Type-Options', response.headers,
                     "X-Content-Type-Options header should be present")
        self.assertIn('X-Frame-Options', response.headers,
                     "X-Frame-Options header should be present")
        self.assertIn('X-XSS-Protection', response.headers,
                     "X-XSS-Protection header should be present")
        
        print("✓ Security middleware integration test passed")


def run_verification():
    """Run all verification tests and return results"""
    import unittest
    
    # Create test suite
    suite = unittest.TestLoader().loadTestsFromTestCase(FinalVerificationTests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return {
        'passed': result.testsRun - len(result.failures) - len(result.errors),
        'failed': len(result.failures) + len(result.errors),
        'total': result.testsRun,
        'failures': [(str(test), str(error)) for test, error in result.failures],
        'errors': [(str(test), str(error)) for test, error in result.errors]
    }


if __name__ == '__main__':
    print("Running final verification tests...")
    
    try:
        results = run_verification()
        
        print(f"\nFinal Verification Results:")
        print(f"Passed: {results['passed']}")
        print(f"Failed: {results['failed']}")
        print(f"Total: {results['total']}")
        
        if results['failed'] > 0:
            print(f"\n⚠️  {results['failed']} test(s) failed. Please review the issues above.")
        else:
            print(f"\n✅ All tests passed! System is ready for production.")
            
        print("Final verification completed!")
        
        # Save results to file
        with open('final_verification_results.json', 'w') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
            
    except Exception as e:
        print(f"Error during verification: {e}")
        import traceback
        traceback.print_exc()