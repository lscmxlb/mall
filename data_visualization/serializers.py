from rest_framework import serializers
from .models import Dashboard, ChartConfig, DataMetric, VisualizationRule


class VisualizationRuleSerializer(serializers.ModelSerializer):
    """Serializer for visualization rules"""
    
    class Meta:
        model = VisualizationRule
        fields = [
            'id', 'name', 'description', 'rule_type', 'rule_config',
            'data_source', 'priority', 'is_active',
            'created_at', 'updated_at', 'owner', 'permission_level',
            'allowed_roles', 'allowed_departments', 'allowed_teams'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DataMetricSerializer(serializers.ModelSerializer):
    """Serializer for data metrics"""
    
    class Meta:
        model = DataMetric
        fields = [
            'id', 'name', 'code', 'description', 'metric_type', 'calculation_formula',
            'data_source', 'aggregation_level', 'is_active', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class ChartConfigSerializer(serializers.ModelSerializer):
    """Serializer for chart configurations"""
    
    class Meta:
        model = ChartConfig
        fields = [
            'id', 'name', 'description', 'dashboard', 'chart_type', 'data_source',
            'query_config', 'visualization_config', 'position', 'refresh_interval',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DashboardSerializer(serializers.ModelSerializer):
    """Serializer for dashboards"""
    chart_configs = ChartConfigSerializer(many=True, read_only=True)
    
    class Meta:
        model = Dashboard
        fields = [
            'id', 'name', 'description', 'layout_config', 'chart_configs',
            'shared_with', 'is_public', 'owner', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['owner', 'created_at', 'updated_at']
        
    def create(self, validated_data):
        dashboard = Dashboard.objects.create(**validated_data)
        return dashboard
        
    def update(self, instance, validated_data):
        # Handle shared_with separately if needed
        shared_with = validated_data.pop('shared_with', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if shared_with is not None:
            instance.shared_with.set(shared_with)
        return instance


class MetricDataSerializer(serializers.Serializer):
    """Serializer for metric data responses"""
    metric_id = serializers.IntegerField()
    metric_name = serializers.CharField()
    timestamp = serializers.DateTimeField()
    value = serializers.FloatField()
    dimensions = serializers.DictField(child=serializers.CharField())
    metadata = serializers.DictField(required=False)


class ChartDataSerializer(serializers.Serializer):
    """Serializer for chart data responses"""
    chart_id = serializers.IntegerField()
    chart_name = serializers.CharField()
    chart_type = serializers.CharField()
    data = serializers.DictField()  # Changed from MetricDataSerializer to DictField
    metadata = serializers.DictField()


class DashboardDataSerializer(serializers.Serializer):
    """Serializer for dashboard data responses"""
    dashboard_id = serializers.IntegerField()
    dashboard_name = serializers.CharField()
    charts = serializers.ListField(child=ChartDataSerializer())
    last_updated = serializers.DateTimeField()