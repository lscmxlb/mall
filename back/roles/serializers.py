import re

from rest_framework import serializers

from .models import Department, Menu, Org, Role


class RoleSerializer(serializers.ModelSerializer):
    user_type_label = serializers.CharField(source='get_user_type_display', read_only=True)
    data_scope_label = serializers.CharField(source='get_data_scope_display', read_only=True)
    user_count = serializers.SerializerMethodField()
    org_ids = serializers.SerializerMethodField()
    dept_ids = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            'id', 'role_code', 'name', 'role_desc',
            'user_type', 'user_type_label', 'data_scope', 'data_scope_label',
            'status', 'sort_order', 'user_count', 'org_ids', 'dept_ids',
        ]

    def get_user_count(self, obj):
        return obj.user_links.count()

    def get_org_ids(self, obj):
        return list(obj.role_orgs.values_list('org_id', flat=True))

    def get_dept_ids(self, obj):
        return list(obj.role_depts.values_list('dept_id', flat=True))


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


class OrgSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source='parent.name', read_only=True, default='')
    department_count = serializers.SerializerMethodField()

    class Meta:
        model = Org
        fields = [
            'id', 'code', 'name', 'parent', 'parent_name',
            'is_default', 'status', 'sort_order', 'department_count',
        ]

    def get_department_count(self, obj):
        return obj.departments.count()

    def validate_parent(self, value):
        node = value
        while node is not None:
            if self.instance is not None and node.pk == self.instance.pk:
                raise serializers.ValidationError('不能选择自身或下级组织作为上级组织')
            node = node.parent
        return value


class DepartmentSerializer(serializers.ModelSerializer):
    org_name = serializers.CharField(source='org.name', read_only=True, default='')

    class Meta:
        model = Department
        fields = ['id', 'org', 'org_name', 'parent', 'name', 'status', 'sort_order']

    def validate_parent(self, value):
        node = value
        while node is not None:
            if self.instance is not None and node.pk == self.instance.pk:
                raise serializers.ValidationError('不能选择自身或下级部门作为上级部门')
            node = node.parent
        return value


class MenuSerializer(serializers.ModelSerializer):
    menu_type_label = serializers.CharField(source='get_menu_type_display', read_only=True)

    class Meta:
        model = Menu
        fields = [
            'id', 'parent', 'menu_name', 'menu_type', 'menu_type_label',
            'route_path', 'icon', 'permission_key', 'sort_order', 'visible', 'status',
        ]
