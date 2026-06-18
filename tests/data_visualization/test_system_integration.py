"""
第七阶段 - 系统集成测试
测试数据可视化功能与各个子系统的集成
"""
import pytest
from django.test import TestCase
from django.contrib.auth.models import User
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json

from data_visualization.models import Dashboard, ChartConfig, DataMetric
from audit.models import OperationLog
from workflow.models import ApprovalRecord
from users.models import User


class SystemIntegrationTest(TestCase):
    """系统集成测试类"""
    
    def setUp(self):
        """测试前准备"""
        # 创建测试用户
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        # 创建仪表盘
        self.dashboard = Dashboard.objects.create(
            name='系统集成测试仪表盘',
            description='用于系统集成测试的仪表盘',
            owner=self.user,
            is_public=False
        )
        
        # 创建审计日志分析图表
        self.audit_chart = ChartConfig.objects.create(
            name='审计日志分析',
            dashboard=self.dashboard,
            chart_type='line',
            data_source='audit',
            query_config={
                'time_field': 'timestamp',
                'value_field': 'count',
                'group_by': 'action_type'
            },
            visualization_config={
                'title': '审计日志趋势',
                'x_axis_label': '时间',
                'y_axis_label': '操作次数'
            }
        )
        
        # 创建审批流程统计图表
        self.workflow_chart = ChartConfig.objects.create(
            name='审批流程统计',
            dashboard=self.dashboard,
            chart_type='bar',
            data_source='workflow',
            query_config={
                'time_field': 'created_at',
                'value_field': 'count',
                'group_by': 'status'
            },
            visualization_config={
                'title': '审批流程状态分布',
                'x_axis_label': '状态',
                'y_axis_label': '流程数量'
            }
        )
        
        # 创建用户行为分析图表
        self.user_behavior_chart = ChartConfig.objects.create(
            name='用户行为分析',
            dashboard=self.dashboard,
            chart_type='pie',
            data_source='users',
            query_config={
                'dimension': 'role',
                'metric': 'active_users'
            },
            visualization_config={
                'title': '用户角色分布',
                'legend_position': 'right'
            }
        )
        
        # 创建系统性能监控图表
        self.performance_chart = ChartConfig.objects.create(
            name='系统性能监控',
            dashboard=self.dashboard,
            chart_type='scatter',
            data_source='system',
            query_config={
                'x_field': 'response_time',
                'y_field': 'error_rate',
                'size_field': 'request_count'
            },
            visualization_config={
                'title': '系统性能散点图',
                'x_axis_label': '响应时间(ms)',
                'y_axis_label': '错误率(%)'
            }
        )

    def test_audit_log_dashboard_integration(self):
        """测试审计日志分析仪表盘集成"""
        # 创建测试审计日志
        for i in range(10):
            AuditLog.objects.create(
                user=self.user,
                action_type='LOGIN' if i % 2 == 0 else 'LOGOUT',
                timestamp=f'2024-03-10 10:{i:02d}:00',
                ip_address='127.0.0.1',
                user_agent='Test Agent'
            )
        
        # 验证图表配置
        chart = ChartConfig.objects.get(name='审计日志分析')
        self.assertEqual(chart.data_source, 'audit')
        self.assertEqual(chart.chart_type, 'line')
        
        # 测试API端点
        response = self.client.post(
            f'/api/chart-data/{chart.id}/',
            json.dumps({
                'time_range': 'last_7_days',
                'filters': {},
                'dimensions': [],
                'metrics': []
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('data', data)
        self.assertIn('metadata', data)

    def test_workflow_statistics_dashboard_integration(self):
        """测试审批流程统计仪表盘集成"""
        # 创建测试审批流程实例
        for i in range(5):
            WorkflowInstance.objects.create(
                name=f'测试流程 {i}',
                status='APPROVED' if i < 3 else 'PENDING',
                created_by=self.user,
                created_at=f'2024-03-10 11:{i:02d}:00'
            )
        
        # 验证图表配置
        chart = ChartConfig.objects.get(name='审批流程统计')
        self.assertEqual(chart.data_source, 'workflow')
        self.assertEqual(chart.chart_type, 'bar')
        
        # 测试API端点
        response = self.client.post(
            f'/api/chart-data/{chart.id}/',
            json.dumps({
                'time_range': 'last_7_days',
                'filters': {},
                'dimensions': [],
                'metrics': []
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('data', data)

    def test_user_behavior_analysis_dashboard_integration(self):
        """测试用户行为分析仪表盘集成"""
        # 创建不同角色的用户
        roles = ['admin', 'manager', 'user', 'guest']
        for i, role in enumerate(roles):
            user = User.objects.create_user(
                username=f'testuser_{role}',
                email=f'{role}@example.com',
                password='testpass123'
            )
            UserProfile.objects.create(
                user=user,
                role=role
            )
        
        # 验证图表配置
        chart = ChartConfig.objects.get(name='用户行为分析')
        self.assertEqual(chart.data_source, 'users')
        self.assertEqual(chart.chart_type, 'pie')
        
        # 测试API端点
        response = self.client.post(
            f'/api/chart-data/{chart.id}/',
            json.dumps({
                'time_range': 'all_time',
                'filters': {},
                'dimensions': [],
                'metrics': []
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('data', data)

    def test_system_performance_monitoring_dashboard_integration(self):
        """测试系统性能监控仪表盘集成"""
        # 验证图表配置
        chart = ChartConfig.objects.get(name='系统性能监控')
        self.assertEqual(chart.data_source, 'system')
        self.assertEqual(chart.chart_type, 'scatter')
        
        # 测试API端点
        response = self.client.post(
            f'/api/chart-data/{chart.id}/',
            json.dumps({
                'time_range': 'last_24_hours',
                'filters': {},
                'dimensions': [],
                'metrics': []
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('data', data)

    @pytest.mark.selenium
    def test_full_dashboard_rendering_with_integration_data(self):
        """使用Selenium测试完整仪表盘渲染"""
        # 启动浏览器
        options = webdriver.ChromeOptions()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        
        driver = webdriver.Chrome(options=options)
        try:
            # 登录
            driver.get('http://localhost:8000/login/')
            username_input = driver.find_element(By.NAME, 'username')
            password_input = driver.find_element(By.NAME, 'password')
            username_input.send_keys('testuser')
            password_input.send_keys('testpass123')
            driver.find_element(By.CSS_SELECTOR, 'button[type="submit"]').click()
            
            # 导航到仪表盘
            driver.get(f'http://localhost:8000/dashboard/{self.dashboard.id}/')
            
            # 等待仪表盘加载
            wait = WebDriverWait(driver, 10)
            dashboard_title = wait.until(
                EC.presence_of_element_located((By.CLASS_NAME, 'dashboard-title'))
            )
            
            # 验证所有图表都已加载
            charts = driver.find_elements(By.CLASS_NAME, 'chart-container')
            self.assertEqual(len(charts), 4)
            
            # 验证每个图表类型
            chart_types = []
            for chart in charts:
                chart_class = chart.get_attribute('class')
                if 'line-chart' in chart_class:
                    chart_types.append('line')
                elif 'bar-chart' in chart_class:
                    chart_types.append('bar')
                elif 'pie-chart' in chart_class:
                    chart_types.append('pie')
                elif 'scatter-chart' in chart_class:
                    chart_types.append('scatter')
            
            expected_types = ['line', 'bar', 'pie', 'scatter']
            self.assertEqual(sorted(chart_types), sorted(expected_types))
            
        finally:
            driver.quit()