import re

from rest_framework import serializers

from .models import Department, Menu, Role


class RoleSerializer(serializers.ModelSerializer):
    user_type_label = serializers.CharField(source='get_user_type_display', read_only=True)
    data_scope_label = serializers.CharField(source='get_data_scope_display', read_only=True)
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            'id', 'role_code', 'name', 'role_desc',
            'user_type', 'user_type_label', 'data_scope', 'data_scope_label',
            'status', 'sort_order', 'user_count',
        ]

    def get_user_count(self, obj):
        return obj.user_links.count()


class RoleWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id', 'role_code', 'name', 'role_desc', 'user_type', 'data_scope', 'status', 'sort_order']

    def validate_role_code(self, value):
        if not re.match(r'^[a-z][a-z0-9_]*$', value):
            raise serializers.ValidationError('角色编码仅支持小写字母/数字/下划线，且以字母开头')
        return value


class RoleMenuItemSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    actions = serializers.ListField(child=serializers.CharField(max_length=32), required=False, default=list)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ['id', 'parent', 'name', 'status', 'sort_order']


class MenuSerializer(serializers.ModelSerializer):
    menu_type_label = serializers.CharField(source='get_menu_type_display', read_only=True)

    class Meta:
        model = Menu
        fields = [
            'id', 'parent', 'menu_name', 'menu_type', 'menu_type_label',
            'route_path', 'icon', 'permission_key', 'sort_order', 'visible', 'status',
        ]
