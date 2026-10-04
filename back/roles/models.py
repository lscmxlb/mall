"""
权限体系六表（D14）：部门 / 角色 / 菜单 / 角色菜单 / 用户角色 / 角色部门。

- 按钮即权限节点，permission_key 为三段式 module:resource:action
- 数据范围四档配置在角色上，多角色取最宽
- 平台平面复用同一套模型，以 Role.user_type 区分（平台/租户）
"""
import re

from django.conf import settings
from django.db import models

PERMISSION_KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')


def validate_permission_key(permission_key):
    """校验三段式权限标识，非法时抛出 ValueError。"""
    if not permission_key or not PERMISSION_KEY_RE.match(permission_key):
        raise ValueError(
            '权限标识必须为 module:resource:action 三段式'
            f'（模块/资源为小写字母、数字、下划线，动作可驼峰）: {permission_key!r}'
        )


class UserType(models.TextChoices):
    PLATFORM = 'platform', '平台'
    TENANT = 'tenant', '租户'


class DataScope(models.TextChoices):
    SELF = 'self', '本人'
    DEPARTMENT = 'department', '本部门'
    DEPARTMENT_BELOW = 'department_below', '本部门及以下'
    ALL = 'all', '全部'


#: 数据范围从窄到宽，多角色取最宽
DATA_SCOPE_ORDER = [
    DataScope.SELF,
    DataScope.DEPARTMENT,
    DataScope.DEPARTMENT_BELOW,
    DataScope.ALL,
]


class Department(models.Model):
    """部门树：数据权限归属维度。"""
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.CASCADE,
        related_name='children', verbose_name='上级部门',
    )
    name = models.CharField(max_length=64, verbose_name='部门名称')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '部门'
        verbose_name_plural = '部门'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name


class Role(models.Model):
    role_code = models.CharField(max_length=64, unique=True, verbose_name='角色编码')
    name = models.CharField(max_length=64, verbose_name='角色名称')
    role_desc = models.CharField(max_length=255, blank=True, default='', verbose_name='角色描述')
    user_type = models.CharField(
        max_length=20, choices=UserType.choices,
        default=UserType.TENANT, verbose_name='适用端',
    )
    data_scope = models.CharField(
        max_length=20, choices=DataScope.choices,
        default=DataScope.SELF, verbose_name='数据范围',
    )
    status = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '角色'
        verbose_name_plural = '角色'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.name}({self.role_code})'


class Menu(models.Model):
    class MenuType(models.IntegerChoices):
        DIRECTORY = 1, '目录'
        MENU = 2, '菜单'
        BUTTON = 3, '按钮'

    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.CASCADE,
        related_name='children', verbose_name='上级菜单',
    )
    menu_name = models.CharField(max_length=64, verbose_name='菜单名称')
    menu_type = models.SmallIntegerField(
        choices=MenuType.choices, default=MenuType.MENU, verbose_name='类型',
    )
    route_path = models.CharField(max_length=128, blank=True, default='', verbose_name='前端路由')
    icon = models.CharField(max_length=64, blank=True, default='', verbose_name='图标')
    permission_key = models.CharField(
        max_length=120, blank=True, null=True, unique=True,
        verbose_name='权限标识(module:resource:action)',
    )
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    visible = models.BooleanField(default=True, verbose_name='是否可见')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '菜单'
        verbose_name_plural = '菜单'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.menu_name}({self.get_menu_type_display()})'


class RoleMenu(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='role_menus', verbose_name='角色')
    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name='role_menus', verbose_name='菜单')
    actions = models.JSONField(default=list, blank=True, verbose_name='允许的动作列表')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '角色菜单'
        verbose_name_plural = '角色菜单'
        unique_together = [('role', 'menu')]

    def __str__(self):
        return f'{self.role.role_code} -> {self.menu.menu_name}'


class UserRole(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='role_links', verbose_name='用户',
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='user_links', verbose_name='角色')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '用户角色'
        verbose_name_plural = '用户角色'
        unique_together = [('user', 'role')]

    def __str__(self):
        return f'{self.user} -> {self.role.role_code}'


class RoleDept(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='role_depts', verbose_name='角色')
    dept = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='role_depts', verbose_name='部门')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '角色部门'
        verbose_name_plural = '角色部门'
        unique_together = [('role', 'dept')]

    def __str__(self):
        return f'{self.role.role_code} -> {self.dept.name}'
