from rest_framework import serializers
from django.contrib.auth.models import User as AuthUser
from .models import User

class UserSerializer(serializers.ModelSerializer):
    """
    用户序列化器
    """
    role_name = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'name', 'email', 'phone',
            'nickname', 'gender', 'city', 'address',
            'is_active', 'date_joined', 'last_login',
            'role_name'
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']
    
    def get_role_name(self, obj):
        if hasattr(obj, 'groups') and obj.groups.exists():
            return obj.groups.first().name
        return '无角色'

class UserCreateSerializer(serializers.ModelSerializer):
    """
    用户创建序列化器（密码字段特殊处理）
    """
    password = serializers.CharField(write_only=True, min_length=6)
    
    class Meta:
        model = User
        fields = [
            'username', 'name', 'email', 'phone', 'password',
            'nickname', 'gender', 'city', 'address',
            'is_active'
        ]
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User.objects.create(**validated_data)
        user.set_password(password)
        user.save()
        return user