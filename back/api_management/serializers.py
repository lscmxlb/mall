from rest_framework import serializers
from .models import APISpec, APIEndpoint, APIMonitoring, SystemHealth, MaintenanceTask
from django.contrib.auth import get_user_model

User = get_user_model()

class APISpecSerializer(serializers.ModelSerializer):
    """API规范序列化器"""
    created_by = serializers.StringRelatedField(read_only=True)
    updated_by = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = APISpec
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

class APIEndpointSerializer(serializers.ModelSerializer):
    """API端点序列化器"""
    api_spec = APISpecSerializer(read_only=True)
    created_by = serializers.StringRelatedField(read_only=True)
    updated_by = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = APIEndpoint
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')

class APIMonitoringSerializer(serializers.ModelSerializer):
    """API监控序列化器"""
    endpoint = APIEndpointSerializer(read_only=True)
    user = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = APIMonitoring
        fields = '__all__'
        read_only_fields = ('timestamp', 'user')

class SystemHealthSerializer(serializers.ModelSerializer):
    """系统健康状态序列化器"""
    checked_by = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = SystemHealth
        fields = '__all__'
        read_only_fields = ('checked_at', 'checked_by')

class MaintenanceTaskSerializer(serializers.ModelSerializer):
    """维护任务序列化器"""
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), 
        required=False,
        allow_null=True
    )
    created_by = serializers.StringRelatedField(read_only=True)
    approved_by = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = MaintenanceTask
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at', 'created_by', 'approved_by', 'approved_at')