import os

from django.conf import settings
from django.core.cache import cache
from django.db import connections

HOST_CACHE_TTL = 60
_HOST_CACHE_KEY = 'tenants:host:{domain}'


def resolve_tenant(domain):
    """按域名解析租户（仅 active），结果缓存 HOST_CACHE_TTL 秒；未绑定返回 None。"""
    key = _HOST_CACHE_KEY.format(domain=domain)
    cached = cache.get(key)
    if cached is not None:
        return cached or None

    from .models import DomainBinding, Tenant

    binding = (
        DomainBinding.objects.select_related('tenant')
        .filter(domain=domain, tenant__status=Tenant.Status.ACTIVE)
        .first()
    )
    tenant = binding.tenant if binding else None
    cache.set(key, tenant or False, HOST_CACHE_TTL)
    return tenant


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
