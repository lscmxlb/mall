from rest_framework import serializers
from .models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from users.models import User as CustomUser

class ApprovalFlowSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovalFlow
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']

class ApprovalNodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovalNode
        fields = '__all__'

class ApprovalRecordSerializer(serializers.ModelSerializer):
    flow_name = serializers.CharField(source='flow.name', read_only=True)
    content_object = serializers.SerializerMethodField()
    current_node_name = serializers.CharField(source='current_node.name', read_only=True)
    
    class Meta:
        model = ApprovalRecord
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']
    
    def get_content_object(self, obj):
        try:
            return str(obj.content_object) if obj.content_object else None
        except Exception:
            return None

class ApprovalLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    record_id = serializers.CharField(source='record.id', read_only=True)
    
    class Meta:
        model = ApprovalLog
        fields = '__all__'
        read_only_fields = ['created_at']

class ApprovalAssignmentSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source='assigned_to.username', read_only=True)
    node_name = serializers.CharField(source='node.name', read_only=True)
    record_id = serializers.CharField(source='record.id', read_only=True)
    
    class Meta:
        model = ApprovalAssignment
        fields = '__all__'
        read_only_fields = ['assigned_at', 'completed_at']