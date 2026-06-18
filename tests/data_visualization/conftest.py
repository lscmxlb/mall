"""
Pytest configuration for data visualization tests.
"""
import os
import sys
import pytest
from django.conf import settings
from django.test.utils import setup_test_environment, teardown_test_environment
from django.db import connection
from django.core.management import call_command

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# Configure Django settings
if not settings.configured:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
    import django
    django.setup()
    setup_test_environment()

from django.contrib.auth.models import User, Group
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from rest_framework.test import APITestCase, APIClient
from rest_framework.authtoken.models import Token

from data_visualization.models import Dashboard, ChartConfig, DataMetric, VisualizationRule


@pytest.fixture(scope='session')
def django_db_setup(django_db_setup, django_db_blocker):
    """Set up database for testing."""
    with django_db_blocker.unblock():
        # Create test database schema
        call_command('migrate', '--run-syncdb', verbosity=0, interactive=False)


@pytest.fixture
def api_client():
    """API client fixture."""
    return APIClient()


@pytest.fixture
def test_user(db):
    """Create a test user."""
    user = User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123'
    )
    return user


@pytest.fixture
def admin_user(db):
    """Create an admin user."""
    user = User.objects.create_superuser(
        username='admin',
        email='admin@example.com',
        password='adminpass123'
    )
    return user


@pytest.fixture
def test_dashboard(test_user):
    """Create a test dashboard."""
    dashboard = Dashboard.objects.create(
        name='Test Dashboard',
        description='Test dashboard for visualization',
        owner=test_user,
        is_public=False
    )
    return dashboard


@pytest.fixture
def test_chart_config(test_dashboard):
    """Create a test chart configuration."""
    chart_config = ChartConfig.objects.create(
        name='Test Chart',
        description='Test chart for visualization',
        dashboard=test_dashboard,
        chart_type='line',
        data_source='audit',
        query_config={
            'filters': {'action_type': 'login'},
            'time_range': 'last_7_days'
        },
        visualization_config={
            'title': 'Login Activity',
            'x_axis': 'timestamp',
            'y_axis': 'count'
        }
    )
    return chart_config


@pytest.fixture
def test_data_metric():
    """Create a test data metric."""
    metric = DataMetric.objects.create(
        name='User Login Count',
        code='user_login_count',
        description='Total number of user logins',
        metric_type='count',
        data_source='audit',
        calculation_formula='COUNT(*)',
        aggregation_level='daily'
    )
    return metric


@pytest.fixture
def auth_token(test_user):
    """Create authentication token for test user."""
    token = Token.objects.create(user=test_user)
    return token.key


@pytest.fixture
def selenium_driver():
    """Selenium WebDriver fixture for browser testing."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    driver = webdriver.Chrome(options=options)
    yield driver
    driver.quit()