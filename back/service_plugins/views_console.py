"""平台控制台插件管理面（挂载于 /console/api/，Token 认证 + platform:plugin:* 权限）。

- 插件注册表查看与平台侧配置（platform_provider 凭证）；
- 租户插件开通状态机操作（申请/通过/驳回/启用/停用）与租户侧配置代管；
- 配置回显一律掩码（******），密文原文不出控制平面。
"""
from django.db.models import Count
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission
from tenants.models import Tenant

from . import services
from .models import ServicePlugin, TenantPlugin
from .protocol import ServicePluginError, registered_codes

VALID_ACTIONS = {'apply', 'approve', 'reject', 'enable', 'disable'}


def _fmt_dt(value):
    return timezone.localtime(value).strftime('%Y-%m-%d %H:%M:%S') if value else ''


def _plugin_brief(plugin):
    return {
        'id': plugin.id,
        'code': plugin.code,
        'name': plugin.name,
        'category': plugin.category,
        'category_label': plugin.get_category_display(),
        'description': plugin.description,
        'credential_modes': plugin.credential_modes,
        'sort': plugin.sort,
        'is_active': plugin.is_active,
        'adapter_registered': plugin.code in registered_codes(),
    }


def _tenant_plugin_brief(plugin, tenant_plugin):
    if tenant_plugin is None:
        return {
            **_plugin_brief(plugin),
            'status': 'none',
            'status_label': '未开通',
            'credential_mode': '',
            'config': {field['key']: '' for field in plugin.tenant_schema_fields},
            'config_ready': False,
            'missing_config_keys': [],
            'apply_note': '',
            'review_note': '',
            'applied_at': '',
            'approved_at': '',
            'updated_at': '',
        }
    return {
        **_plugin_brief(plugin),
        'status': tenant_plugin.status,
        'status_label': tenant_plugin.get_status_display(),
        'credential_mode': tenant_plugin.credential_mode,
        'config': services.mask_tenant_config(tenant_plugin),
        'config_ready': services.config_ready(tenant_plugin),
        'missing_config_keys': services.missing_config_keys(tenant_plugin),
        'apply_note': tenant_plugin.apply_note,
        'review_note': tenant_plugin.review_note,
        'applied_at': _fmt_dt(tenant_plugin.applied_at),
        'approved_at': _fmt_dt(tenant_plugin.approved_at),
        'updated_at': _fmt_dt(tenant_plugin.updated_at),
    }


def _find_tenant(code):
    return Tenant.objects.filter(code=code).first()


def _find_plugin(code):
    return ServicePlugin.objects.filter(code=code).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:view')
def plugin_list(request):
    stats = {}
    for row in TenantPlugin.objects.values('plugin_id', 'status').annotate(n=Count('id')):
        stats.setdefault(row['plugin_id'], {})[row['status']] = row['n']
    results = []
    for plugin in ServicePlugin.objects.order_by('sort', 'id'):
        by_status = stats.get(plugin.id, {})
        results.append({
            **_plugin_brief(plugin),
            'tenant_stats': {
                'applied': by_status.get(TenantPlugin.Status.APPLIED, 0),
                'approved': by_status.get(TenantPlugin.Status.APPROVED, 0),
                'enabled': by_status.get(TenantPlugin.Status.ENABLED, 0),
                'disabled': by_status.get(TenantPlugin.Status.DISABLED, 0),
                'rejected': by_status.get(TenantPlugin.Status.REJECTED, 0),
                'total': sum(by_status.values()),
            },
        })
    return Response({'results': results, 'count': len(results)})


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:view')
def plugin_detail(request, code):
    plugin = _find_plugin(code)
    if plugin is None:
        return Response({'detail': '插件不存在'}, status=404)
    tenants = [
        {
            'tenant_code': tp.tenant.code,
            'tenant_name': tp.tenant.name,
            'status': tp.status,
            'status_label': tp.get_status_display(),
            'credential_mode': tp.credential_mode,
            'config_ready': services.config_ready(tp),
            'updated_at': _fmt_dt(tp.updated_at),
        }
        for tp in TenantPlugin.objects.filter(plugin=plugin).select_related('tenant').order_by('tenant__code')
    ]
    return Response({
        'plugin': {
            **_plugin_brief(plugin),
            'config_schema': plugin.config_schema,
            'platform_config_schema': plugin.platform_config_schema,
            'secret_keys': plugin.secret_keys,
            'platform_secret_keys': plugin.platform_secret_keys,
        },
        'platform_config': services.mask_platform_config(plugin),
        'platform_config_ready': services.platform_config_ready(plugin),
        'tenants': tenants,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:update')
def plugin_set_platform_config(request, code):
    plugin = _find_plugin(code)
    if plugin is None:
        return Response({'detail': '插件不存在'}, status=404)
    data = request.data.get('config') or {}
    clear_secrets = request.data.get('clear_secrets') or []
    if not isinstance(data, dict):
        return Response({'detail': 'config 需为对象'}, status=400)
    if not isinstance(clear_secrets, list):
        return Response({'detail': 'clear_secrets 需为数组'}, status=400)
    try:
        services.set_platform_config(plugin, data, clear_secrets)
    except ServicePluginError as exc:
        return Response({'detail': str(exc)}, status=400)
    return Response({
        'plugin': plugin.code,
        'platform_config': services.mask_platform_config(plugin),
        'platform_config_ready': services.platform_config_ready(plugin),
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:view')
def tenant_plugins_list(request, code):
    tenant = _find_tenant(code)
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    existing = {
        tp.plugin_id: tp
        for tp in TenantPlugin.objects.filter(tenant=tenant).select_related('plugin')
    }
    results = [
        _tenant_plugin_brief(plugin, existing.get(plugin.id))
        for plugin in ServicePlugin.objects.filter(is_active=True).order_by('sort', 'id')
    ]
    return Response({'tenant': {'code': tenant.code, 'name': tenant.name}, 'results': results})


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:update')
def tenant_plugin_action(request, code):
    tenant = _find_tenant(code)
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    action = str(request.data.get('action', '')).strip()
    if action not in VALID_ACTIONS:
        return Response({'detail': f'action 需为 {"/".join(sorted(VALID_ACTIONS))}'}, status=400)
    plugin = _find_plugin(str(request.data.get('plugin', '')).strip())
    if plugin is None:
        return Response({'detail': '插件不存在'}, status=404)
    note = str(request.data.get('note') or '').strip()
    credential_mode = request.data.get('credential_mode') or None
    try:
        if action == 'apply':
            tenant_plugin = services.apply_plugin(tenant, plugin, credential_mode=credential_mode, note=note)
        else:
            tenant_plugin = services.get_tenant_plugin(tenant, plugin)
            if tenant_plugin is None:
                return Response({'detail': '该租户未申请此插件'}, status=404)
            if action == 'approve':
                services.approve_plugin(tenant_plugin, note)
            elif action == 'reject':
                services.reject_plugin(tenant_plugin, note)
            else:
                services.set_activation_enabled(tenant_plugin, action == 'enable')
    except ServicePluginError as exc:
        return Response({'detail': str(exc)}, status=400)
    return Response(_tenant_plugin_brief(plugin, tenant_plugin))


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:plugin:update')
def tenant_plugin_config(request, code):
    tenant = _find_tenant(code)
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    plugin = _find_plugin(str(request.data.get('plugin', '')).strip())
    if plugin is None:
        return Response({'detail': '插件不存在'}, status=404)
    tenant_plugin = services.get_tenant_plugin(tenant, plugin)
    if tenant_plugin is None:
        return Response({'detail': '该租户未申请此插件'}, status=404)
    data = request.data.get('config') or {}
    clear_secrets = request.data.get('clear_secrets') or []
    if not isinstance(data, dict):
        return Response({'detail': 'config 需为对象'}, status=400)
    if not isinstance(clear_secrets, list):
        return Response({'detail': 'clear_secrets 需为数组'}, status=400)
    try:
        services.set_tenant_config(tenant_plugin, data, clear_secrets)
    except ServicePluginError as exc:
        return Response({'detail': str(exc)}, status=400)
    return Response({
        'plugin': plugin.code,
        'config': services.mask_tenant_config(tenant_plugin),
        'config_ready': services.config_ready(tenant_plugin),
        'missing_config_keys': services.missing_config_keys(tenant_plugin),
    })
