"""
D14 权限计算层：三段式权限键集合、数据范围档位、版本化缓存。

缓存策略：值缓存的 key 带「当前连接库 + 全局版本号」两重维度；
角色/菜单/授权任一变更 → 版本号 +1 → 全部库的用户缓存整体失效（即时生效，权限不进 JWT）。
库维度是必需项：同一进程同时服务控制平面与各租户平面（LocMemCache/Redis 均为进程外共享），
若缺少库维度，平台超管（控制库）与租户同 pk 用户的权限键会互相污染（M4 回归实证）。
bulk_create / 裸 SQL 等不触发信号的操作需手动调用 invalidate_permissions()。
"""
from django.core.cache import cache
from django.db import connection

from .models import (
    DATA_SCOPE_ORDER,
    DataScope,
    Department,
    Menu,
    Org,
    Role,
    RoleDept,
    RoleMenu,
    RoleOrg,
    validate_permission_key,  # noqa: F401  (对外统一从此模块引用)
)

PERM_VERSION_KEY = 'rbac:perm_version'
PERM_CACHE_TTL = 300


def _cache_scope():
    """缓存库维度：当前连接绑定的库（控制平面 db_control 与各租户库互不污染）。"""
    return str(connection.settings_dict.get('NAME') or 'default')


def _cache_key(kind, *parts):
    """权限缓存键：rbac:{kind}:{库}:{业务参数}:{全局版本号}。"""
    return ':'.join(('rbac', kind, _cache_scope(), *(str(p) for p in parts), str(_perm_version())))


def _perm_version():
    version = cache.get(PERM_VERSION_KEY)
    if version is None:
        version = 1
        cache.set(PERM_VERSION_KEY, version, None)
    return version


def invalidate_permissions():
    """版本号 +1，全部权限缓存整体失效。"""
    try:
        cache.incr(PERM_VERSION_KEY)
    except ValueError:
        cache.set(PERM_VERSION_KEY, _perm_version() + 1, None)


def _expand_menu_keys(menu, actions):
    """菜单节点自身 permission_key + 在其三段键前两段上展开 actions。"""
    keys = set()
    if not menu.permission_key:
        return keys
    keys.add(menu.permission_key)
    parts = menu.permission_key.split(':')
    if len(parts) == 3:
        module, resource, _ = parts
        for action in actions or []:
            keys.add(f'{module}:{resource}:{action}')
    return keys


def all_menu_keys():
    """全部启用菜单的权限键集合（含按钮节点，超管视为持有全集）。"""
    cache_key = _cache_key('all_keys')
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    keys = frozenset(
        Menu.objects.filter(status=True)
        .exclude(permission_key__isnull=True)
        .exclude(permission_key='')
        .values_list('permission_key', flat=True)
    )
    cache.set(cache_key, keys, PERM_CACHE_TTL)
    return keys


def user_permission_keys(user):
    """用户全部有效权限键（多角色并集；超管为全集）。"""
    if user is None or not getattr(user, 'is_authenticated', False):
        return frozenset()
    if user.is_superuser:
        return all_menu_keys()
    cache_key = _cache_key('perms', user.pk)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    keys = set()
    role_menus = RoleMenu.objects.filter(
        role__status=True,
        role__user_links__user=user,
        menu__status=True,
    ).select_related('menu')
    for role_menu in role_menus:
        keys |= _expand_menu_keys(role_menu.menu, role_menu.actions)
    result = frozenset(keys)
    cache.set(cache_key, result, PERM_CACHE_TTL)
    return result


def user_data_scope(user):
    """用户数据范围（启用角色取最宽档位；超管为 all）。"""
    if user is None or not getattr(user, 'is_authenticated', False):
        return DataScope.SELF
    if user.is_superuser:
        return DataScope.ALL
    cache_key = _cache_key('scope', user.pk)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    scope = str(DataScope.SELF)
    best = DATA_SCOPE_ORDER.index(DataScope.SELF)
    values = (
        Role.objects.filter(status=True, user_links__user=user)
        .values_list('data_scope', flat=True)
        .distinct()
    )
    for value in values:
        if value in DATA_SCOPE_ORDER:
            index = DATA_SCOPE_ORDER.index(value)
            if index > best:
                best, scope = index, value
    cache.set(cache_key, scope, PERM_CACHE_TTL)
    return scope


def user_department_id(user):
    """用户所属部门（经 AdminProfile 扩展位）。"""
    profile = getattr(user, 'admin_profile', None)
    if profile is None:
        return None
    return profile.department_id


def department_subtree_ids(department_id, include_self=True):
    """部门子树 id 列表（含自身可选）。"""
    if not department_id:
        return []
    ids = [department_id] if include_self else []
    frontier = [department_id]
    while frontier:
        frontier = list(
            Department.objects.filter(parent_id__in=frontier).values_list('id', flat=True)
        )
        ids.extend(frontier)
    return ids


def default_org():
    """默认组织（数据归属兜底）：优先 is_default，其次启用组织里 sort 最前的。"""
    org = Org.objects.filter(is_default=True, status=True).first()
    if org is not None:
        return org
    return Org.objects.filter(status=True).order_by('sort_order', 'id').first()


def user_org_id(user):
    """用户所属组织（未配置时回退默认组织）。"""
    profile = getattr(user, 'admin_profile', None) if user is not None else None
    org_id = getattr(profile, 'org_id', None) if profile is not None else None
    if org_id:
        return org_id
    org = default_org()
    return org.id if org is not None else None


def user_org_ids(user):
    """可见组织 = 角色授权组织 ∪ 本人所属组织。

    返回 None 表示「完全没有组织配置」（既无角色授权也无本人组织），
    此时组织维度跳过，按原有部门/本人口径过滤，避免存量账号被整体锁死。
    """
    grants = set(
        RoleOrg.objects.filter(role__status=True, role__user_links__user=user)
        .values_list('org_id', flat=True)
    )
    profile = getattr(user, 'admin_profile', None)
    own = getattr(profile, 'org_id', None) if profile is not None else None
    if own:
        grants.add(own)
    if not grants:
        return None
    return sorted(grants)


def user_scope_dept_ids(user, scope):
    """可见部门：角色授权部门 ∪ 本人部门（含下级取决于档位）。"""
    ids = set(
        RoleDept.objects.filter(role__status=True, role__user_links__user=user)
        .values_list('dept_id', flat=True)
    )
    own = user_department_id(user)
    if own:
        if scope == DataScope.DEPARTMENT_BELOW:
            ids.update(department_subtree_ids(own, include_self=True))
        else:
            ids.add(own)
    return sorted(ids)


def has_permission(user, permission_key):
    """判断用户是否持有指定三段式权限键。"""
    validate_permission_key(permission_key)
    if user is None or not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return True
    return permission_key in user_permission_keys(user)


def user_menu_tree(user, tenant=None):
    """当前用户可见菜单树（D13：模块开关 ∩ 角色权限）。

    - 仅返回目录/菜单节点（按钮节点不进树，前端按钮控制用权限键集合）
    - 菜单节点需持有自身 permission_key 且所属模块对租户开通（'module:resource:action' 首段为模块名）
    - 目录节点随可见子节点存在；visible=False 节点不下发（数据保留）
    - 超管可见全部启用且 visible 的节点
    """
    from tenants.modules import MODULE_PATH_PREFIXES
    from tenants.services import module_enabled

    nodes = list(
        Menu.objects.filter(status=True, menu_type__in=(Menu.MenuType.DIRECTORY, Menu.MenuType.MENU))
        .order_by('sort_order', 'id')
    )
    children_map = {}
    for node in nodes:
        children_map.setdefault(node.parent_id, []).append(node)

    granted = user_permission_keys(user)
    is_super = user is not None and getattr(user, 'is_superuser', False)

    def qualified(node):
        if not node.permission_key:
            return True
        if not is_super and node.permission_key not in granted:
            return False
        module = node.permission_key.split(':')[0]
        if tenant is not None and module in MODULE_PATH_PREFIXES and not module_enabled(tenant, module):
            return False
        return True

    def build(parent_id):
        result = []
        for node in children_map.get(parent_id, []):
            if not node.visible:
                continue
            children = build(node.id)
            if node.menu_type == Menu.MenuType.DIRECTORY:
                if not children:
                    continue
            elif not qualified(node) and not children:
                continue
            result.append({
                'id': node.id,
                'parent_id': parent_id,
                'menu_name': node.menu_name,
                'menu_type': node.menu_type,
                'route_path': node.route_path,
                'icon': node.icon,
                'sort_order': node.sort_order,
                'permission_key': node.permission_key,
                'children': children,
            })
        return result

    return build(None)
