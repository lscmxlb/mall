"""
Data Visualization Services Module

This module provides core services for data aggregation, metric calculation,
and visualization data processing.
"""

import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from django.core.cache import cache
from django.db.models import Q, Count, Sum, Avg, Min, Max
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from ..models import (
    Dashboard, ChartConfig, DataMetric, MetricDataPoint,
    VisualizationRule
)
from audit.models import OperationLog
from workflow.models import ApprovalRecord, ApprovalFlow
from users.models import User

logger = logging.getLogger(__name__)

class DataAggregationService:
    """
    Service for aggregating and processing data from various sources
    """
    
    def __init__(self):
        self.data_sources = {
            'audit': self._get_audit_data,
            'workflow': self._get_workflow_data,
            'users': self._get_user_data,
            'tools': self._get_tools_data,
        }
    
    def get_chart_data(self, chart_config: ChartConfig, **kwargs) -> Dict[str, Any]:
        """
        Get processed data for a specific chart configuration
        
        Args:
            chart_config: ChartConfig instance
            **kwargs: Additional parameters like time_range, filters, etc.
            
        Returns:
            Dict containing processed chart data
        """
        try:
            # Get raw data from source
            data_source = chart_config.data_source
            if data_source not in self.data_sources:
                raise ValueError(f"Unsupported data source: {data_source}")
            
            raw_data = self.data_sources[data_source](chart_config, **kwargs)
            
            # Apply visualization rules
            processed_data = self._apply_visualization_rules(
                raw_data, chart_config.visualization_config
            )
            
            # Add metadata
            metadata = {
                'chart_id': chart_config.id,
                'chart_name': chart_config.name,
                'chart_type': chart_config.chart_type,
                'data_source': chart_config.data_source,
                'last_updated': timezone.now().isoformat(),
                'record_count': len(processed_data.get('data', [])),
            }
            
            return {
                'data': processed_data,
                'metadata': metadata
            }
            
        except Exception as e:
            logger.error(f"Error getting chart data for chart {chart_config.id}: {str(e)}")
            raise
    
    def _get_audit_data(self, chart_config: ChartConfig, **kwargs) -> Dict[str, Any]:
        """Get audit log data"""
        time_range = kwargs.get('time_range', 'last_7_days')
        filters = kwargs.get('filters', {})
        
        # Determine date range
        end_date = timezone.now()
        if time_range == 'last_24_hours':
            start_date = end_date - timedelta(hours=24)
        elif time_range == 'last_7_days':
            start_date = end_date - timedelta(days=7)
        elif time_range == 'last_30_days':
            start_date = end_date - timedelta(days=30)
        else:
            start_date = end_date - timedelta(days=7)
        
        # Build query
        query = OperationLog.objects.filter(
            timestamp__range=(start_date, end_date)
        )
        
        # Apply filters
        if 'action' in filters:
            query = query.filter(action=filters['action'])
        if 'category' in filters:
            query = query.filter(category=filters['category'])
        if 'user_id' in filters:
            query = query.filter(user_id=filters['user_id'])
        
        # Group by date for time series charts
        if chart_config.chart_type in ['line', 'area']:
            # Aggregate by day
            data = []
            current_date = start_date.date()
            end_date_only = end_date.date()
            
            while current_date <= end_date_only:
                day_start = timezone.make_aware(datetime.combine(current_date, datetime.min.time()))
                day_end = timezone.make_aware(datetime.combine(current_date, datetime.max.time()))
                
                count = query.filter(
                    timestamp__range=(day_start, day_end)
                ).count()
                
                data.append({
                    'date': current_date.isoformat(),
                    'value': count
                })
                
                current_date += timedelta(days=1)
            
            return {
                'labels': [item['date'] for item in data],
                'datasets': [{
                    'label': '操作数量',
                    'data': [item['value'] for item in data],
                    'type': chart_config.chart_type
                }]
            }
        
        # For other chart types, return categorized data
        else:
            # Group by action type
            action_counts = query.values('action').annotate(count=Count('id'))
            labels = []
            values = []
            
            for item in action_counts:
                labels.append(item['action'])
                values.append(item['count'])
            
            return {
                'labels': labels,
                'datasets': [{
                    'label': '操作统计',
                    'data': values,
                    'type': chart_config.chart_type
                }]
            }
    
    def _get_workflow_data(self, chart_config: ChartConfig, **kwargs) -> Dict[str, Any]:
        """Get workflow data"""
        time_range = kwargs.get('time_range', 'last_7_days')
        filters = kwargs.get('filters', {})
        
        end_date = timezone.now()
        if time_range == 'last_24_hours':
            start_date = end_date - timedelta(hours=24)
        elif time_range == 'last_7_days':
            start_date = end_date - timedelta(days=7)
        elif time_range == 'last_30_days':
            start_date = end_date - timedelta(days=30)
        else:
            start_date = end_date - timedelta(days=7)
        
        query = ApprovalRecord.objects.filter(
            created_at__range=(start_date, end_date)
        )
        
        # Apply status filter
        if 'status' in filters:
            query = query.filter(status=filters['status'])
        
        # Group by status for pie/bar charts
        if chart_config.chart_type in ['pie', 'bar']:
            status_counts = query.values('status').annotate(count=Count('id'))
            labels = []
            values = []
            
            for item in status_counts:
                labels.append(item['status'])
                values.append(item['count'])
            
            return {
                'labels': labels,
                'datasets': [{
                    'label': '审批状态',
                    'data': values,
                    'type': chart_config.chart_type
                }]
            }
        
        # For time series, group by day
        else:
            data = []
            current_date = start_date.date()
            end_date_only = end_date.date()
            
            while current_date <= end_date_only:
                day_start = timezone.make_aware(datetime.combine(current_date, datetime.min.time()))
                day_end = timezone.make_aware(datetime.combine(current_date, datetime.max.time()))
                
                count = query.filter(
                    created_at__range=(day_start, day_end)
                ).count()
                
                data.append({
                    'date': current_date.isoformat(),
                    'value': count
                })
                
                current_date += timedelta(days=1)
            
            return {
                'labels': [item['date'] for item in data],
                'datasets': [{
                    'label': '审批请求数量',
                    'data': [item['value'] for item in data],
                    'type': chart_config.chart_type
                }]
            }
    
    def _get_user_data(self, chart_config: ChartConfig, **kwargs) -> Dict[str, Any]:
        """Get user activity data"""
        time_range = kwargs.get('time_range', 'last_7_days')
        
        end_date = timezone.now()
        if time_range == 'last_24_hours':
            start_date = end_date - timedelta(hours=24)
        elif time_range == 'last_7_days':
            start_date = end_date - timedelta(days=7)
        elif time_range == 'last_30_days':
            start_date = end_date - timedelta(days=30)
        else:
            start_date = end_date - timedelta(days=7)
        
        # Get active users (users with operations in the time range)
        active_users = OperationLog.objects.filter(
            timestamp__range=(start_date, end_date)
        ).values('user__username').annotate(count=Count('id')).order_by('-count')[:10]
        
        labels = []
        values = []
        
        for user in active_users:
            labels.append(user['user__username'])
            values.append(user['count'])
        
        return {
            'labels': labels,
            'datasets': [{
                'label': '活跃用户操作数',
                'data': values,
                'type': chart_config.chart_type
            }]
        }
    
    def _get_tools_data(self, chart_config: ChartConfig, **kwargs) -> Dict[str, Any]:
        """Get tools usage data"""
        time_range = kwargs.get('time_range', 'last_7_days')
        
        end_date = timezone.now()
        if time_range == 'last_24_hours':
            start_date = end_date - timedelta(hours=24)
        elif time_range == 'last_7_days':
            start_date = end_date - timedelta(days=7)
        elif time_range == 'last_30_days':
            start_date = end_date - timedelta(days=30)
        else:
            start_date = end_date - timedelta(days=7)
        
        # This assumes there's a ToolUsageLog model
        # If it doesn't exist, return empty data
        try:
            from tools.models import ToolUsageLog
            tool_usage = ToolUsageLog.objects.filter(
                timestamp__range=(start_date, end_date)
            ).values('tool_name').annotate(count=Count('id'))
            
            labels = []
            values = []
            
            for usage in tool_usage:
                labels.append(usage['tool_name'])
                values.append(usage['count'])
            
            return {
                'labels': labels,
                'datasets': [{
                    'label': '工具使用次数',
                    'data': values,
                    'type': chart_config.chart_type
                }]
            }
        except ImportError:
            # Tools app might not have ToolUsageLog
            return {
                'labels': [],
                'datasets': [{
                    'label': '工具使用数据',
                    'data': [],
                    'type': chart_config.chart_type
                }]
            }
    
    def _apply_visualization_rules(self, data: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
        """Apply visualization configuration rules to data"""
        # Apply color schemes
        if 'colorScheme' in config:
            data['colorScheme'] = config['colorScheme']
        
        # Apply formatting
        if 'numberFormat' in config:
            data['numberFormat'] = config['numberFormat']
        
        # Apply thresholds
        if 'thresholds' in config:
            data['thresholds'] = config['thresholds']
        
        return data


class MetricCalculationService:
    """
    Service for calculating and managing data metrics
    """
    
    def __init__(self):
        self.metric_calculators = {
            'count': self._calculate_count,
            'sum': self._calculate_sum,
            'avg': self._calculate_avg,
            'min': self._calculate_min,
            'max': self._calculate_max,
            'rate': self._calculate_rate,
            'trend': self._calculate_trend,
        }
    
    def calculate_metric(self, metric: DataMetric, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Calculate a specific metric based on its configuration
        
        Args:
            metric: DataMetric instance
            **kwargs: Additional parameters
            
        Returns:
            Calculated metric value or None
        """
        if metric.metric_type not in self.metric_calculators:
            logger.warning(f"Unsupported metric type: {metric.metric_type}")
            return None
        
        try:
            calculator = self.metric_calculators[metric.metric_type]
            result = calculator(metric, **kwargs)
            
            if result is not None:
                # Store the result in MetricDataPoint
                timestamp = kwargs.get('timestamp', timezone.now())
                dimension_values = kwargs.get('dimension_values', {})
                
                MetricDataPoint.objects.update_or_create(
                    metric=metric,
                    timestamp=timestamp,
                    defaults={
                        'value': result,
                        'dimension_values': dimension_values
                    }
                )
            
            return {
                'metric_code': metric.code,
                'value': result,
                'timestamp': timestamp.isoformat() if hasattr(timestamp, 'isoformat') else str(timestamp),
                'dimensions': dimension_values
            }
            
        except Exception as e:
            logger.error(f"Error calculating metric {metric.code}: {str(e)}")
            return None
    
    def _calculate_count(self, metric: DataMetric, **kwargs) -> float:
        """Calculate count metric"""
        data_source = metric.data_source
        timestamp = kwargs.get('timestamp', timezone.now())
        
        if data_source == 'audit':
            return float(OperationLog.objects.filter(
                timestamp__date=timestamp.date()
            ).count())
        elif data_source == 'workflow':
            return float(ApprovalRecord.objects.filter(
                created_at__date=timestamp.date()
            ).count())
        elif data_source == 'users':
            return float(User.objects.filter(
                date_joined__date=timestamp.date()
            ).count())
        else:
            return 0.0
    
    def _calculate_sum(self, metric: DataMetric, **kwargs) -> float:
        """Calculate sum metric"""
        # This would depend on the specific metric configuration
        # For now, return a placeholder
        return 0.0
    
    def _calculate_avg(self, metric: DataMetric, **kwargs) -> float:
        """Calculate average metric"""
        data_source = metric.data_source
        timestamp = kwargs.get('timestamp', timezone.now())
        
        if data_source == 'workflow':
            # Average approval time
            records = ApprovalRecord.objects.filter(
                created_at__date=timestamp.date(),
                approved_at__isnull=False
            )
            if records.exists():
                total_time = sum(
                    (record.approved_at - record.created_at).total_seconds()
                    for record in records
                )
                avg_time = total_time / records.count()
                return avg_time / 60  # Return in minutes
            return 0.0
        return 0.0
    
    def _calculate_min(self, metric: DataMetric, **kwargs) -> float:
        """Calculate minimum metric"""
        return 0.0
    
    def _calculate_max(self, metric: DataMetric, **kwargs) -> float:
        """Calculate maximum metric"""
        return 0.0
    
    def _calculate_rate(self, metric: DataMetric, **kwargs) -> float:
        """Calculate rate metric"""
        data_source = metric.data_source
        timestamp = kwargs.get('timestamp', timezone.now())
        
        if data_source == 'workflow':
            # Approval success rate
            total_records = ApprovalRecord.objects.filter(
                created_at__date=timestamp.date()
            ).count()
            approved_records = ApprovalRecord.objects.filter(
                created_at__date=timestamp.date(),
                status='approved'
            ).count()
            
            if total_records > 0:
                return (approved_records / total_records) * 100
            return 0.0
        return 0.0
    
    def _calculate_trend(self, metric: DataMetric, **kwargs) -> float:
        """Calculate trend metric"""
        # Compare current value with previous period
        current_value = self.calculate_metric(metric, **kwargs)
        if current_value is None:
            return 0.0
        
        # Get previous period value
        timestamp = kwargs.get('timestamp', timezone.now())
        prev_timestamp = timestamp - timedelta(days=1)
        prev_kwargs = kwargs.copy()
        prev_kwargs['timestamp'] = prev_timestamp
        
        prev_value = self.calculate_metric(metric, **prev_kwargs)
        if prev_value is None:
            return 0.0
        
        if prev_value['value'] == 0:
            return 0.0
        
        trend = ((current_value['value'] - prev_value['value']) / prev_value['value']) * 100
        return trend


# Utility functions
def get_available_data_sources() -> List[str]:
    """Get list of available data sources"""
    return ['audit', 'workflow', 'users', 'tools']


def get_available_chart_types() -> List[str]:
    """Get list of available chart types"""
    return ['line', 'bar', 'pie', 'scatter', 'area', 'table', 'kpi', 'heatmap']


def validate_chart_config(config: Dict[str, Any]) -> bool:
    """Validate chart configuration"""
    required_fields = ['name', 'data_source', 'chart_type']
    for field in required_fields:
        if field not in config:
            return False
    
    if config['data_source'] not in get_available_data_sources():
        return False
    
    if config['chart_type'] not in get_available_chart_types():
        return False
    
    return True