from rest_framework import serializers
from .models import Role
from django.contrib.auth.models import Permission

class RoleSerializer(serializers.ModelSerializer):
    """
    角色序列化器
    """
    permission_names = serializers.SerializerMethodField()
    
    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'permission_names']
        read_only_fields = ['id']
    
    def get_permission_names(self, obj):
        return [perm.name for perm in obj.permissions.all()]

class RoleCreateSerializer(serializers.ModelSerializer):
    """
    角色创建序列化器（权限ID列表）
    """
    permission_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )
    
    class Meta:
        model = Role
        fields = ['name', 'description', 'permission_ids']
    
    def create(self, validated_data):
        permission_ids = validated_data.pop('permission_ids', [])
        role = Role.objects.create(**validated_data)
        
        if permission_ids:
            permissions = Permission.objects.filter(id__in=permission_ids)
            role.permissions.set(permissions)
        
        return role