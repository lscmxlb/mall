from rest_framework import serializers
from django.contrib.auth.models import User
from .models import BatchOperation, BatchOperationItem, SystemConfig, CacheEntry, Config

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name']

class BatchOperationSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = BatchOperation
        fields = [
            'id', 'user', 'operation_type', 'status', 'total_items',
            'processed_items', 'failed_items', 'description',
            'created_at', 'updated_at', 'completed_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'completed_at']

class BatchOperationItemSerializer(serializers.ModelSerializer):
    content_object = serializers.SerializerMethodField()
    
    class Meta:
        model = BatchOperationItem
        fields = [
            'id', 'batch_operation', 'content_type', 'object_id',
            'content_object', 'status', 'error_message', 'processed_at'
        ]
        read_only_fields = ['id', 'processed_at']
    
    def get_content_object(self, obj):
        if hasattr(obj.content_object, '__str__'):
            return str(obj.content_object)
        return f'{obj.content_type.model} #{obj.object_id}'

class SystemConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemConfig
        fields = ['key', 'value', 'description', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

class CacheEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = CacheEntry
        fields = ['key', 'value', 'expires_at', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

class ConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = Config
        fields = ['id', 'key', 'group', 'value', 'value_type', 'description', 'is_public', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']