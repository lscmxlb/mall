import os
import secrets
from contextlib import contextmanager

from django.conf import settings
from django.core.cache import cache
from django.db import connections

_HOST_CACHE_KEY = 'tenants:host:{domain}'


def resolve_tenant(domain):
    """按域名解析租户（任意状态，状态判定由调用方处理）；未绑定返回 None。结果缓存 TTL 秒。"""
    key = _HOST_CACHE_KEY.format(domain=domain)
    cached = cache.get(key)
    if cached is not None:
        return cached or None

    from .models import DomainBinding

    binding = DomainBinding.objects.select_related('tenant').filter(domain=domain).first()
    tenant = binding.tenant if binding else None
    cache.set(key, tenant or False, getattr(settings, 'TENANT_HOST_CACHE_TTL', 60))
    return tenant


def invalidate_tenant_cache(tenant):
    """清除该租户名下域名的路由缓存（仅本进程 LocMemCache 有效，跨进程靠 TTL 到期）。"""
    for domain in tenant.domains.values_list('domain', flat=True):
        cache.delete(_HOST_CACHE_KEY.format(domain=domain))


def tenant_db_config(tenant):
    """由租户记录生成租户平面连接配置（sqlite 下 db_name 视为相对 BASE_DIR 的文件名）。"""
    config = dict(settings.DATABASES[settings.TENANT_DB_ALIAS])
    name = tenant.db_name
    if config['ENGINE'] == 'django.db.backends.sqlite3' and not os.path.isabs(name):
        name = str(settings.BASE_DIR / name)
    config['NAME'] = name
    return config


def activate_tenant(tenant):
    """把租户平面（default）连接切换到指定租户库。

    settings_dict 只在本线程的连接对象上重新绑定，不改动 settings.DATABASES 共享配置。
    """
    conn = connections[settings.TENANT_DB_ALIAS]
    config = tenant_db_config(tenant)
    if conn.settings_dict.get('NAME') == config['NAME']:
        return
    conn.close()
    conn.settings_dict = config


def reset_tenant_connection():
    """把租户平面连接恢复为基础配置（未绑定域名时使用，防止线程复用上一次激活的租户库）。"""
    conn = connections[settings.TENANT_DB_ALIAS]
    base = settings.DATABASES[settings.TENANT_DB_ALIAS]
    if str(conn.settings_dict.get('NAME')) == str(base.get('NAME')):
        return
    conn.close()
    conn.settings_dict = dict(base)


@contextmanager
def tenant_db(tenant):
    """临时切换到指定租户库执行操作，退出时恢复基础连接。"""
    activate_tenant(tenant)
    try:
        yield
    finally:
        reset_tenant_connection()


def migrate_tenant(tenant, verbosity=0):
    """对指定租户库执行全部租户平面迁移（幂等，可重复执行）。"""
    from django.core.management import call_command

    with tenant_db(tenant):
        call_command('migrate', database=settings.TENANT_DB_ALIAS, interactive=False, verbosity=verbosity)


def module_enabled(tenant, code):
    """租户模块开关：无租户级覆盖记录时取注册表默认（默认全开）。"""
    from .models import ModuleRegistry, TenantModule

    override = (
        TenantModule.objects.filter(tenant=tenant, module__code=code)
        .values_list('enabled', flat=True)
        .first()
    )
    if override is not None:
        return override
    default = (
        ModuleRegistry.objects.filter(code=code)
        .values_list('is_default_enabled', flat=True)
        .first()
    )
    return bool(default)


def enabled_module_codes(tenant):
    """租户当前启用的模块码集合（注册表 ∩ 租户覆盖），供菜单过滤等使用。"""
    from .models import ModuleRegistry, TenantModule

    overrides = dict(
        TenantModule.objects.filter(tenant=tenant).values_list('module__code', 'enabled')
    )
    return {
        code
        for code, default in ModuleRegistry.objects.values_list('code', 'is_default_enabled')
        if overrides.get(code, default)
    }


def set_tenant_status(tenant, status):
    """变更租户状态并清除路由缓存。"""
    tenant.status = status
    tenant.save(update_fields=['status', 'updated_at'])
    invalidate_tenant_cache(tenant)
    return tenant


def provision_tenant(code, name=None, domain=None, db_name=None, admin_username=None, admin_password=None):
    """开通租户（幂等）：建档→建库迁移→管理员账号→绑定域名→置为 active。

    返回 (tenant, notes)；域名被其他租户占用时抛 ValueError。
    """
    from django.contrib.auth.models import User

    from .models import DomainBinding, Tenant

    normalized_domain = domain.strip().lower() if domain else None
    if normalized_domain:
        existing = DomainBinding.objects.filter(domain=normalized_domain).first()
        if existing and existing.tenant.code != code:
            raise ValueError(f'域名 {normalized_domain} 已被租户 {existing.tenant.code} 绑定')

    tenant, created = Tenant.objects.get_or_create(
        code=code,
        defaults={
            'name': name or code,
            'status': Tenant.Status.PROVISIONING,
            'db_name': db_name or f'db_tenant_{code}.sqlite3',
        },
    )
    notes = [f'租户记录：{"新建" if created else "已存在"}（库 {tenant.db_name}）']

    migrate_tenant(tenant)

    username = admin_username or f'{code}_admin'
    password = admin_password or secrets.token_urlsafe(9)
    with tenant_db(tenant):
        user, user_created = User.objects.get_or_create(username=username)
        if user_created:
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save()
            notes.append(f'管理员账号：{username} / {password}')
        else:
            notes.append(f'管理员账号已存在：{username}（密码未改动）')

    if normalized_domain:
        if DomainBinding.objects.filter(domain=normalized_domain).exists():
            notes.append(f'域名已绑定：{normalized_domain}')
        else:
            DomainBinding.objects.create(tenant=tenant, domain=normalized_domain)
            notes.append(f'域名绑定：{normalized_domain}')

    if tenant.status != Tenant.Status.ACTIVE:
        tenant.status = Tenant.Status.ACTIVE
        tenant.save(update_fields=['status', 'updated_at'])
    invalidate_tenant_cache(tenant)
    return tenant, notes
