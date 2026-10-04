from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.cache import cache
from django.http import HttpResponse
from django.conf import settings
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import csv
from io import StringIO
import html

from .models import Dashboard, ChartConfig, DataMetric, VisualizationRule
from .serializers import (
    DashboardSerializer, ChartConfigSerializer, 
    DataMetricSerializer, VisualizationRuleSerializer,
    ChartDataSerializer, DashboardDataSerializer
)
from .services import DataAggregationService, MetricCalculationService

logger = logging.getLogger(__name__)

class DashboardViewSet(viewsets.ModelViewSet):
    """
    仪表盘管理视图集
    """
    serializer_class = DashboardSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        # 只返回当前用户有权限访问的仪表盘
        if self.request.user.is_superuser:
            return Dashboard.objects.all()
        return Dashboard.objects.filter(owner=self.request.user) | \
               Dashboard.objects.filter(shared_with=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
    
    def retrieve(self, request, *args, **kwargs):
        """重写retrieve方法以添加XSS防护"""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        data = serializer.data
        
        # 对所有字符串字段进行HTML转义
        escaped_data = self._escape_strings(data)
        return Response(escaped_data)
    
    def _escape_strings(self, data):
        """递归转义字典中的字符串值"""
        if isinstance(data, dict):
            return {k: self._escape_strings(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._escape_strings(item) for item in data]
        elif isinstance(data, str):
            return html.escape(data)
        else:
            return data

class ChartConfigViewSet(viewsets.ModelViewSet):
    """
    图表配置管理视图集
    """
    serializer_class = ChartConfigSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        dashboard_id = self.request.query_params.get('dashboard_id')
        if dashboard_id:
            return ChartConfig.objects.filter(dashboard_id=dashboard_id)
        return ChartConfig.objects.all()

class DataMetricViewSet(viewsets.ReadOnlyModelViewSet):
    """
    数据指标只读视图集
    """
    serializer_class = DataMetricSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return DataMetric.objects.all()

class VisualizationRuleViewSet(viewsets.ModelViewSet):
    """
    可视化规则管理视图集
    """
    serializer_class = VisualizationRuleSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return VisualizationRule.objects.all()

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def get_chart_data(request, chart_config_id):
    """获取图表数据"""
    try:
        chart_config = get_object_or_404(ChartConfig, id=chart_config_id)
        
        # 验证用户是否有权限访问此图表
        if not has_chart_access(request.user, chart_config):
            return Response(
                {'error': 'Permission denied'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 获取请求参数
        time_range = request.GET.get('time_range', 'last_7_days')
        filters = json.loads(request.GET.get('filters', '{}'))
        dimensions = json.loads(request.GET.get('dimensions', '[]'))
        metrics = json.loads(request.GET.get('metrics', '[]'))
        
        # 生成缓存键
        cache_key = generate_cache_key(
            chart_config_id, time_range, filters, dimensions, metrics
        )
        
        # 尝试从缓存获取数据
        cached_data = cache.get(cache_key)
        if cached_data:
            logger.info(f"Cache hit for chart {chart_config_id}")
            return Response(cached_data)
        
        # 计算数据
        data_service = DataAggregationService()
        chart_data = data_service.get_chart_data(
            chart_config=chart_config,
            time_range=time_range,
            filters=filters,
            dimensions=dimensions,
            metrics=metrics
        )
        
        # 序列化数据
        serializer = ChartDataSerializer(data=chart_data)
        if serializer.is_valid():
            response_data = serializer.data
            
            # 缓存数据（15分钟）
            cache.set(cache_key, response_data, 900)
            
            return Response(response_data)
        else:
            return Response(
                serializer.errors, 
                status=status.HTTP_400_BAD_REQUEST
            )
            
    except Exception as e:
        logger.error(f"Error fetching chart data: {str(e)}")
        return Response(
            {'error': 'Internal server error'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def get_dashboard_data(request, dashboard_id):
    """获取仪表盘数据"""
    try:
        dashboard = get_object_or_404(Dashboard, id=dashboard_id)
        
        # 验证权限
        if not has_dashboard_access(request.user, dashboard):
            return Response(
                {'error': 'Permission denied'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 获取所有图表配置
        chart_configs = dashboard.chart_configs.all()
        dashboard_data = {
            'dashboard_id': dashboard.id,
            'dashboard_name': dashboard.name,
            'charts': []
        }
        
        # 并行获取每个图表的数据
        for chart_config in chart_configs:
            try:
                data_service = DataAggregationService()
                chart_data = data_service.get_chart_data(
                    chart_config=chart_config,
                    time_range=request.GET.get('time_range', 'last_7_days'),
                    filters=json.loads(request.GET.get('filters', '{}')),
                    dimensions=[],
                    metrics=[]
                )
                dashboard_data['charts'].append({
                    'chart_id': chart_config.id,
                    'chart_name': chart_config.name,
                    'chart_type': chart_config.chart_type,
                    'data': chart_data.get('data', {}),
                    'metadata': chart_data.get('metadata', {})
                })
            except Exception as e:
                logger.error(f"Error fetching chart {chart_config.id}: {str(e)}")
                dashboard_data['charts'].append({
                    'chart_id': chart_config.id,
                    'chart_name': chart_config.name,
                    'chart_type': chart_config.chart_type,
                    'data': {'error': 'Failed to load data'},
                    'metadata': {}
                })
        
        # 使用DashboardDataSerializer序列化
        serializer = DashboardDataSerializer(data=dashboard_data)
        if serializer.is_valid():
            return Response(serializer.validated_data)
        else:
            return Response(
                serializer.errors, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
    except Exception as e:
        logger.error(f"Error fetching dashboard data: {str(e)}")
        return Response(
            {'error': 'Internal server error'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def export_dashboard(request, dashboard_id):
    """导出仪表盘数据"""
    try:
        dashboard = get_object_or_404(Dashboard, id=dashboard_id)
        
        # 验证权限
        if not has_dashboard_access(request.user, dashboard):
            return Response(
                {'error': 'Permission denied'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 获取导出格式
        export_format = request.GET.get('format', 'csv')
        
        # 获取仪表盘数据
        chart_configs = dashboard.chart_configs.all()
        dashboard_data = {
            'dashboard': DashboardSerializer(dashboard).data,
            'charts': []
        }
        
        for chart_config in chart_configs:
            try:
                data_service = DataAggregationService()
                chart_data = data_service.get_chart_data(
                    chart_config=chart_config,
                    time_range=request.GET.get('time_range', 'last_7_days'),
                    filters=json.loads(request.GET.get('filters', '{}')),
                    dimensions=[],
                    metrics=[]
                )
                dashboard_data['charts'].append({
                    'chart_config': ChartConfigSerializer(chart_config).data,
                    'data': chart_data
                })
            except Exception as e:
                logger.error(f"Error fetching chart {chart_config.id}: {str(e)}")
                dashboard_data['charts'].append({
                    'chart_config': ChartConfigSerializer(chart_config).data,
                    'data': {'error': 'Failed to load data'}
                })
        
        # 根据格式导出
        if export_format == 'csv':
            return export_to_csv(dashboard_data)
        elif export_format == 'pdf':
            return export_to_pdf(dashboard_data)
        else:
            return Response(
                {'error': 'Unsupported format'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
            
    except Exception as e:
        logger.error(f"Error exporting dashboard: {str(e)}")
        return Response(
            {'error': 'Internal server error'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def clear_cache_view(request):
    """清除缓存"""
    cache.clear()
    return Response({'status': 'Cache cleared'})

def export_to_csv(data):
    """导出为CSV"""
    output = StringIO()
    writer = csv.writer(output)
    
    # 写入仪表盘信息
    writer.writerow(['Dashboard', data['dashboard']['name']])
    writer.writerow(['Description', data['dashboard']['description']])
    writer.writerow([])
    
    # 写入每个图表的数据
    for chart in data['charts']:
        writer.writerow([f"Chart: {chart['chart_config']['name']}"])
        if 'data' in chart and 'labels' in chart['data'] and 'datasets' in chart['data']:
            for dataset in chart['data']['datasets']:
                writer.writerow([f"Dataset: {dataset.get('label', 'Unnamed')}"])
                labels = chart['data']['labels']
                values = dataset.get('data', [])
                for i, label in enumerate(labels):
                    if i < len(values):
                        # 转义CSV中的特殊字符
                        safe_label = str(label).replace('"', '""')
                        safe_value = str(values[i]).replace('"', '""')
                        writer.writerow([f'"{safe_label}"', f'"{safe_value}"'])
        writer.writerow([])
    
    response = HttpResponse(output.getvalue(), content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="dashboard_export.csv"'
    return response

def export_to_pdf(data):
    """导出为PDF - 简单实现，实际项目中应使用专业PDF库"""
    # 转义HTML特殊字符
    content = f"Dashboard: {html.escape(data['dashboard']['name'])}\n"
    content += f"Description: {html.escape(data['dashboard']['description'])}\n\n"
    
    for chart in data['charts']:
        content += f"Chart: {html.escape(chart['chart_config']['name'])}\n"
        if 'data' in chart and 'labels' in chart['data'] and 'datasets' in chart['data']:
            for dataset in chart['data']['datasets']:
                content += f"Dataset: {html.escape(dataset.get('label', 'Unnamed'))}\n"
                labels = chart['data']['labels']
                values = dataset.get('data', [])
                for i, label in enumerate(labels):
                    if i < len(values):
                        content += f"{html.escape(str(label))}: {html.escape(str(values[i]))}\n"
        content += "\n"
    
    response = HttpResponse(content, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="dashboard_export.pdf"'
    return response

def has_chart_access(user, chart_config):
    """检查用户是否有权限访问图表"""
    dashboard = chart_config.dashboard
    if user == dashboard.owner or user.is_superuser:
        return True
    return dashboard.shared_with.filter(id=user.id).exists()

def has_dashboard_access(user, dashboard):
    """检查用户是否有权限访问仪表盘"""
    if user == dashboard.owner or user.is_superuser:
        return True
    return dashboard.shared_with.filter(id=user.id).exists()

def generate_cache_key(chart_config_id, time_range, filters, dimensions, metrics):
    """生成缓存键"""
    key_parts = [
        'chart_data',
        str(chart_config_id),
        time_range,
        json.dumps(filters, sort_keys=True),
        json.dumps(dimensions, sort_keys=True),
        json.dumps(metrics, sort_keys=True)
    ]
    return ':'.join(key_parts)

# 系统集成相关的专用视图
class AuditLogVisualizationAPIView(APIView):
    """
    审计日志可视化API
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        from audit.models import OperationLog
        # 实现审计日志数据聚合逻辑
        pass

class WorkflowAnalysisAPIView(APIView):
    """
    审批流程分析API
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        from workflow.models import ApprovalRecord
        # 实现审批流程数据分析逻辑
        pass

class UserBehaviorAnalysisAPIView(APIView):
    """
    用户行为分析API
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        from users.models import CustomUser
        from audit.models import OperationLog
        # 实现用户行为分析逻辑
        pass