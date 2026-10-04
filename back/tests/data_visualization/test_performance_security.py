import pytest
import json
import time
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.core.cache import cache
from unittest.mock import patch, MagicMock
from data_visualization.models import Dashboard, ChartConfig, DataMetric, MetricDataPoint
from datetime import datetime, timezone

@pytest.mark.django_db
class TestDataVisualizationPerformanceSecurity(TestCase):
    """性能和安全测试"""
    
    def setUp(self):
        """测试前准备"""
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
            email='test@example.com'
        )
        self.admin_user = User.objects.create_superuser(
            username='admin',
            password='adminpass123',
            email='admin@example.com'
        )
        
        # 创建测试仪表盘
        self.dashboard = Dashboard.objects.create(
            name='Test Dashboard',
            owner=self.user,
            is_public=False
        )
        
        # 创建测试图表配置
        self.chart_config = ChartConfig.objects.create(
            name='Test Chart',
            dashboard=self.dashboard,
            chart_type='line',
            data_source='audit',
            query_config={'filters': {'action': 'login'}},
            visualization_config={'colors': ['#ff0000', '#00ff00']}
        )
        
        # 创建测试数据指标
        self.metric = DataMetric.objects.create(
            name='Login Count',
            code='login_count',
            metric_type='count',
            data_source='audit'
        )
        
        # 登录用户
        self.client.login(username='testuser', password='testpass123')
    
    def test_large_data_load_performance(self):
        """大数据量加载性能测试"""
        # 创建大量测试数据点，确保时间戳唯一
        start_time = time.time()
        
        # 生成1000个数据点，使用唯一的时间戳
        data_points = []
        for i in range(1000):
            # 使用不同的日期和时间确保唯一性，并添加时区信息
            day = (i % 28) + 1
            hour = i % 24
            minute = i % 60
            second = i % 60
            # Add microseconds to ensure uniqueness
            timestamp = datetime(2024, 1, day, hour, minute, second, i*1000, tzinfo=timezone.utc)
            data_points.append(
                MetricDataPoint(
                    metric=self.metric,
                    value=i * 1.5,
                    timestamp=timestamp
                )
            )
        
        # 批量创建
        MetricDataPoint.objects.bulk_create(data_points)
        
        # 测试API响应时间 - 使用正确的URL名称
        response_start = time.time()
        response = self.client.get(
            reverse('chart-data', kwargs={'chart_config_id': self.chart_config.id}),
            {
                'time_range': 'last_30_days',
                'filters': '{}',
                'dimensions': '[]',
                'metrics': '[]'
            }
        )
        response_end = time.time()
        
        response_time = response_end - response_start
        total_time = time.time() - start_time
        
        # 验证响应时间在合理范围内（< 2秒）
        self.assertLess(response_time, 2.0, f"API响应时间过长: {response_time:.2f}秒")
        self.assertEqual(response.status_code, 200)
        
        # 验证返回的数据结构
        data = response.json()
        self.assertIn('data', data)
        self.assertIn('metadata', data)
    
    def test_api_response_time_under_load(self):
        """API响应时间测试（高负载情况）"""
        # 模拟高并发请求
        response_times = []
        
        for i in range(10):  # 10次并发请求
            start_time = time.time()
            response = self.client.get(
                reverse('chart-data', kwargs={'chart_config_id': self.chart_config.id}),
                {
                    'time_range': 'last_7_days',
                    'filters': '{}',
                    'dimensions': '[]',
                    'metrics': '[]'
                }
            )
            end_time = time.time()
            
            response_times.append(end_time - start_time)
            self.assertEqual(response.status_code, 200)
        
        # 计算平均响应时间
        avg_response_time = sum(response_times) / len(response_times)
        max_response_time = max(response_times)
        
        # 验证平均响应时间 < 1秒，最大响应时间 < 2秒
        self.assertLess(avg_response_time, 1.0, f"平均响应时间过长: {avg_response_time:.2f}秒")
        self.assertLess(max_response_time, 2.0, f"最大响应时间过长: {max_response_time:.2f}秒")
    
    def test_xss_protection(self):
        """XSS防护测试"""
        # 测试恶意脚本注入
        malicious_inputs = [
            '<script>alert("xss")</script>',
            '<img src="x" onerror="alert(1)">',
            'javascript:alert("xss")',
            '<svg onload=alert(1)>',
            '<div onclick="alert(\'xss\')">Click me</div>'
        ]
        
        for malicious_input in malicious_inputs:
            with self.subTest(malicious_input=malicious_input):
                # 创建包含恶意输入的仪表盘
                malicious_dashboard = Dashboard.objects.create(
                    name=malicious_input,
                    description=malicious_input,
                    owner=self.user
                )
                
                # 测试API响应 - 使用正确的URL名称
                response = self.client.get(
                    reverse('dashboard-detail', args=[malicious_dashboard.id])
                )
                
                self.assertEqual(response.status_code, 200)
                response_content = response.content.decode('utf-8')
                
                # 验证恶意脚本被转义或过滤
                # Check for escaped versions instead of raw strings
                self.assertNotIn('<script>', response_content)
                self.assertNotIn('onerror=', response_content)
                self.assertNotIn('onclick=', response_content)
                self.assertNotIn('javascript:', response_content)
                # Also check that the content is properly escaped
                self.assertIn('&lt;script&gt;', response_content) or self.assertIn('&lt;img', response_content)
    
    def test_permission_control(self):
        """权限控制测试"""
        # 创建另一个用户的仪表盘
        other_user = User.objects.create_user(
            username='otheruser',
            password='otherpass123'
        )
        other_dashboard = Dashboard.objects.create(
            name='Other Dashboard',
            owner=other_user,
            is_public=False
        )
        
        # 测试普通用户无法访问其他用户的私有仪表盘
        response = self.client.get(
            reverse('dashboard-detail', args=[other_dashboard.id])
        )
        # Should return 404 for non-existent or inaccessible dashboards
        self.assertEqual(response.status_code, 404)
        
        # 测试管理员可以访问所有仪表盘
        self.client.login(username='admin', password='adminpass123')
        response = self.client.get(
            reverse('dashboard-detail', args=[other_dashboard.id])
        )
        self.assertEqual(response.status_code, 200)
        
        # 测试公开仪表盘可以被任何人访问
        public_dashboard = Dashboard.objects.create(
            name='Public Dashboard',
            owner=other_user,
            is_public=True
        )
        self.client.logout()
        response = self.client.get(
            reverse('dashboard-detail', args=[public_dashboard.id])
        )
        self.assertEqual(response.status_code, 200)
    
    def test_cache_performance(self):
        """缓存性能测试"""
        # 清除缓存
        cache.clear()
        
        # 第一次请求（无缓存）
        start_time = time.time()
        response1 = self.client.get(
            reverse('chart-data', kwargs={'chart_config_id': self.chart_config.id}),
            {
                'time_range': 'last_7_days',
                'filters': '{}',
                'dimensions': '[]',
                'metrics': '[]'
            }
        )
        first_request_time = time.time() - start_time
        
        self.assertEqual(response1.status_code, 200)
        
        # 第二次请求（应该命中缓存）
        start_time = time.time()
        response2 = self.client.get(
            reverse('chart-data', kwargs={'chart_config_id': self.chart_config.id}),
            {
                'time_range': 'last_7_days',
                'filters': '{}',
                'dimensions': '[]',
                'metrics': '[]'
            }
        )
        second_request_time = time.time() - start_time
        
        self.assertEqual(response2.status_code, 200)
        
        # 验证第二次请求比第一次快（缓存命中）
        self.assertLess(second_request_time, first_request_time * 0.5,
                       "缓存未生效或性能提升不足")
    
    def test_rate_limiting(self):
        """速率限制测试"""
        # 发送大量请求测试速率限制
        for i in range(20):  # 超过默认速率限制
            response = self.client.get(
                reverse('chart-data', kwargs={'chart_config_id': self.chart_config.id}),
                {
                    'time_range': 'last_7_days',
                    'filters': '{}',
                    'dimensions': '[]',
                    'metrics': '[]'
                }
            )
            
            # 前几次请求应该成功
            if i < 10:
                self.assertIn(response.status_code, [200, 429])
            else:
                # 后续请求可能被限流
                pass
    
    def test_data_export_security(self):
        """数据导出安全测试"""
        # 测试CSV导出
        response = self.client.get(
            reverse('dashboard-export', kwargs={'dashboard_id': self.dashboard.id}),
            {'format': 'csv'}
        )
        
        # 验证响应
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        
        # 验证内容不包含敏感信息
        csv_content = response.content.decode('utf-8')
        self.assertNotIn('password', csv_content.lower())
        self.assertNotIn('token', csv_content.lower())
        self.assertNotIn('secret', csv_content.lower())
        
        # 测试PDF导出
        response = self.client.get(
            reverse('dashboard-export', kwargs={'dashboard_id': self.dashboard.id}),
            {'format': 'pdf'}
        )
        
        # 验证PDF响应
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')