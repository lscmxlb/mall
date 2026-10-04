from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import OperationLog

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name']

class OperationLogSerializer(serializers.ModelSerializer):
    user_info = UserSerializer(source='user', read_only=True)
    model_name = serializers.SerializerMethodField()
    
    class Meta:
        model = OperationLog
        fields = [
            'id', 'user', 'user_info', 'timestamp', 'ip_address', 
            'action', 'description', 'changes', 'level', 'category',
            'model_name', 'object_id'
        ]
    
    def get_model_name(self, obj):
        if obj.content_type:
            return obj.content_type.model
        return None