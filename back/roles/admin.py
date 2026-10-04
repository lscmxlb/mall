from django.contrib import admin

from .models import Department, Menu, Role, RoleDept, RoleMenu, UserRole


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'parent', 'status', 'sort_order']
    list_filter = ['status']


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['id', 'role_code', 'name', 'user_type', 'data_scope', 'status', 'sort_order']
    list_filter = ['user_type', 'data_scope', 'status']
    search_fields = ['role_code', 'name']


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = ['id', 'menu_name', 'menu_type', 'parent', 'permission_key', 'route_path', 'status']
    list_filter = ['menu_type', 'status', 'visible']
    search_fields = ['menu_name', 'permission_key']


@admin.register(RoleMenu)
class RoleMenuAdmin(admin.ModelAdmin):
    list_display = ['id', 'role', 'menu', 'actions']
    list_filter = ['role']


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'role']


@admin.register(RoleDept)
class RoleDeptAdmin(admin.ModelAdmin):
    list_display = ['id', 'role', 'dept']
