"""
D14 权限体系重建：六表模型 + 旧 Role 改造 + 种子数据。

说明：
- 旧 roles.Role(name/description/permissions) 整体改造为 D14 模型，旧行按映射转换
  （'管理员' → tenant_admin），旧 auth.Permission M2M 随之移除。
- 菜单种子为 Phase 0 最小树（数据看板 / 财务会计 / 系统设置），完整业务树在
  菜单后端驱动任务（#14 翻改 admin 写死菜单）时扩充。
- 依赖 users.0002 是为了保证全新库 migrate 时旧 '管理员' 行先于本迁移存在
  （users.0002 已修正为使用历史模型）。
"""
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def migrate_legacy_roles(apps, schema_editor):
    """旧角色行转换为 D14 角色（仅租户平面）。"""
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    legacy_map = {
        '管理员': ('tenant_admin', '租户管理员', 'all'),
    }
    Role = apps.get_model('roles', 'Role')
    for role in Role.objects.all():
        code, name, scope = legacy_map.get(role.name, (f'legacy_role_{role.pk}', role.name, 'self'))
        role.role_code = code
        role.name = name
        role.role_desc = ''
        role.user_type = 'tenant'
        role.data_scope = scope
        role.status = True
        role.save(update_fields=['role_code', 'name', 'role_desc', 'user_type', 'data_scope', 'status'])


def seed_rbac(apps, schema_editor):
    """种子：总部部门 / 最小菜单树 / 默认角色 / 超管角色绑定（仅租户平面；平台平面见 console.0001）。"""
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Department = apps.get_model('roles', 'Department')
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

    Department.objects.get_or_create(name='总部', defaults={'sort_order': 1})

    menus = [
        # id, parent_id, menu_name, menu_type, route_path, icon, permission_key, sort_order
        (1, None, '数据看板', 2, '/dashboard', 'HomeFilled', 'dashboard:view', 0),
        (2, None, '系统设置', 1, '/settings', 'Setting', None, 90),
        (20, 2, '角色权限', 2, '/settings/role', 'UserFilled', 'settings:role:view', 1),
        (201, 20, '新增角色', 3, '', '', 'settings:role:create', 1),
        (202, 20, '编辑角色', 3, '', '', 'settings:role:update', 2),
        (203, 20, '删除角色', 3, '', '', 'settings:role:delete', 3),
        (21, 2, '菜单管理', 2, '/settings/menu', 'Menu', 'settings:menu:view', 2),
        (211, 21, '新增菜单', 3, '', '', 'settings:menu:create', 1),
        (212, 21, '编辑菜单', 3, '', '', 'settings:menu:update', 2),
        (213, 21, '删除菜单', 3, '', '', 'settings:menu:delete', 3),
        (22, 2, '部门管理', 2, '/settings/dept', 'OfficeBuilding', 'settings:dept:view', 3),
        (221, 22, '新增部门', 3, '', '', 'settings:dept:create', 1),
        (222, 22, '编辑部门', 3, '', '', 'settings:dept:update', 2),
        (223, 22, '删除部门', 3, '', '', 'settings:dept:delete', 3),
        (3, None, '财务会计', 1, '/finance', 'Money', None, 40),
        (30, 3, '会计初始化', 2, '/finance/accounting', 'Coin', 'finance:accounting:view', 1),
        (301, 30, '开账', 3, '', '', 'finance:accounting:open', 1),
    ]
    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort in menus:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id,
                'menu_name': name,
                'menu_type': menu_type,
                'route_path': route,
                'icon': icon,
                'permission_key': perm_key,
                'sort_order': sort,
                'visible': True,
                'status': True,
            },
        )

    tenant_admin, _ = Role.objects.update_or_create(
        role_code='tenant_admin',
        defaults={
            'name': '租户管理员',
            'role_desc': '租户内全部权限',
            'user_type': 'tenant',
            'data_scope': 'all',
            'status': True,
            'sort_order': 1,
        },
    )
    staff, _ = Role.objects.update_or_create(
        role_code='staff',
        defaults={
            'name': '员工',
            'role_desc': '基础员工，仅本人数据',
            'user_type': 'tenant',
            'data_scope': 'self',
            'status': True,
            'sort_order': 2,
        },
    )

    for menu in Menu.objects.all():
        actions = ['view'] if menu.menu_type == 3 else ['view', 'create', 'update', 'delete']
        RoleMenu.objects.get_or_create(
            role_id=tenant_admin.pk, menu_id=menu.pk, defaults={'actions': actions},
        )

    staff_grants = {1: ['view'], 30: ['view']}
    for menu_id, actions in staff_grants.items():
        RoleMenu.objects.get_or_create(
            role_id=staff.pk, menu_id=menu_id, defaults={'actions': actions},
        )

    for user in User.objects.filter(is_superuser=True):
        UserRole.objects.get_or_create(user_id=user.pk, role_id=tenant_admin.pk)


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0002_alter_role_permissions'),
        ('users', '0002_create_permissions_and_roles'),
    ]

    operations = [
        migrations.CreateModel(
            name='Department',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=64, verbose_name='部门名称')),
                ('status', models.BooleanField(default=True, verbose_name='是否启用')),
                ('sort_order', models.IntegerField(default=0, verbose_name='排序')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('parent', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='children', to='roles.department', verbose_name='上级部门')),
            ],
            options={
                'verbose_name': '部门',
                'verbose_name_plural': '部门',
                'ordering': ['sort_order', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Menu',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('menu_name', models.CharField(max_length=64, verbose_name='菜单名称')),
                ('menu_type', models.SmallIntegerField(choices=[(1, '目录'), (2, '菜单'), (3, '按钮')], default=2, verbose_name='类型')),
                ('route_path', models.CharField(blank=True, default='', max_length=128, verbose_name='前端路由')),
                ('icon', models.CharField(blank=True, default='', max_length=64, verbose_name='图标')),
                ('permission_key', models.CharField(blank=True, max_length=120, null=True, unique=True, verbose_name='权限标识(module:resource:action)')),
                ('sort_order', models.IntegerField(default=0, verbose_name='排序')),
                ('visible', models.BooleanField(default=True, verbose_name='是否可见')),
                ('status', models.BooleanField(default=True, verbose_name='是否启用')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('parent', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='children', to='roles.menu', verbose_name='上级菜单')),
            ],
            options={
                'verbose_name': '菜单',
                'verbose_name_plural': '菜单',
                'ordering': ['sort_order', 'id'],
            },
        ),
        migrations.CreateModel(
            name='RoleMenu',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('actions', models.JSONField(blank=True, default=list, verbose_name='允许的动作列表')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('menu', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_menus', to='roles.menu', verbose_name='菜单')),
                ('role', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_menus', to='roles.role', verbose_name='角色')),
            ],
            options={
                'verbose_name': '角色菜单',
                'verbose_name_plural': '角色菜单',
                'unique_together': {('role', 'menu')},
            },
        ),
        migrations.CreateModel(
            name='UserRole',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('role', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='user_links', to='roles.role', verbose_name='角色')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_links', to='auth.user', verbose_name='用户')),
            ],
            options={
                'verbose_name': '用户角色',
                'verbose_name_plural': '用户角色',
                'unique_together': {('user', 'role')},
            },
        ),
        migrations.CreateModel(
            name='RoleDept',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('dept', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_depts', to='roles.department', verbose_name='部门')),
                ('role', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='role_depts', to='roles.role', verbose_name='角色')),
            ],
            options={
                'verbose_name': '角色部门',
                'verbose_name_plural': '角色部门',
                'unique_together': {('role', 'dept')},
            },
        ),
        migrations.RemoveField(
            model_name='role',
            name='permissions',
        ),
        migrations.RemoveField(
            model_name='role',
            name='description',
        ),
        migrations.AlterField(
            model_name='role',
            name='name',
            field=models.CharField(max_length=64, verbose_name='角色名称'),
        ),
        migrations.AddField(
            model_name='role',
            name='role_code',
            field=models.CharField(max_length=64, null=True, verbose_name='角色编码'),
        ),
        migrations.AddField(
            model_name='role',
            name='role_desc',
            field=models.CharField(blank=True, default='', max_length=255, verbose_name='角色描述'),
        ),
        migrations.AddField(
            model_name='role',
            name='user_type',
            field=models.CharField(choices=[('platform', '平台'), ('tenant', '租户')], default='tenant', max_length=20, verbose_name='适用端'),
        ),
        migrations.AddField(
            model_name='role',
            name='data_scope',
            field=models.CharField(choices=[('self', '本人'), ('department', '本部门'), ('department_below', '本部门及以下'), ('all', '全部')], default='self', max_length=20, verbose_name='数据范围'),
        ),
        migrations.AddField(
            model_name='role',
            name='status',
            field=models.BooleanField(default=True, verbose_name='是否启用'),
        ),
        migrations.AddField(
            model_name='role',
            name='sort_order',
            field=models.IntegerField(default=0, verbose_name='排序'),
        ),
        migrations.AddField(
            model_name='role',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='role',
            name='updated_at',
            field=models.DateTimeField(auto_now=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.RunPython(migrate_legacy_roles, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='role',
            name='role_code',
            field=models.CharField(max_length=64, unique=True, verbose_name='角色编码'),
        ),
        migrations.AlterModelOptions(
            name='role',
            options={'verbose_name': '角色', 'verbose_name_plural': '角色', 'ordering': ['sort_order', 'id']},
        ),
        migrations.RunPython(seed_rbac, migrations.RunPython.noop),
    ]
