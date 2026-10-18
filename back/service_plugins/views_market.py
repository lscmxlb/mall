"""租户平面 SaaS 插件市场（/api/service-plugins/market/）。

租户只看到平台启用的插件；可发起开通申请、维护租户侧凭证、审核通过后启用/停用。
平台审核仍在控制平面 /console/api/service-plugins/ 完成。
"""
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import ServicePlugin, TenantPlugin
from .protocol import ServicePluginError, registered_codes

MARKET_PERMISSION = 'core:plugin:view'


def _tenant(request):
    return getattr(request, 'tenant', None)


def _status_label(status):
    if status == 'none':
        return '未开通'
    return dict(TenantPlugin.Status.choices).get(status, status)


def _schema_for_tenant(plugin):
    """租户侧可见的配置 Schema（不含平台侧字段）。"""
    return {'fields': plugin.tenant_schema_fields}


def _market_item(plugin, tenant_plugin, platform_ready):
    status = tenant_plugin.status if tenant_plugin else 'none'
    config = services.mask_tenant_config(tenant_plugin) if tenant_plugin else {
        field['key']: '' for field in plugin.tenant_schema_fields
    }
    config_ready = services.config_ready(tenant_plugin) if tenant_plugin else False
    return {
        'code': plugin.code,
        'name': plugin.name,
        'category': plugin.category,
        'category_label': plugin.get_category_display(),
        'description': plugin.description,
        'credential_modes': plugin.credential_modes,
        'credential_mode': tenant_plugin.credential_mode if tenant_plugin else '',
        'adapter_registered': plugin.code in registered_codes(),
        'status': status,
        'status_label': _status_label(status),
        'config': config,
        'config_schema': _schema_for_tenant(plugin),
        'config_ready': config_ready,
        'platform_config_ready': platform_ready,
        'missing_config_keys': services.missing_config_keys(tenant_plugin) if tenant_plugin else [],
        'apply_note': tenant_plugin.apply_note if tenant_plugin else '',
        'review_note': tenant_plugin.review_note if tenant_plugin else '',
        'can_apply': status in ('none', 'rejected'),
        'can_config': status in ('applied', 'approved', 'enabled', 'disabled'),
        'can_enable': status in ('approved', 'disabled') and config_ready,
        'can_disable': status == 'enabled',
    }


def _load(request, code):
    tenant = _tenant(request)
    if tenant is None:
        return None, None, None, Response({'detail': '无法识别租户'}, status=400)
    plugin = ServicePlugin.objects.filter(code=code, is_active=True).first()
    if plugin is None:
        return tenant, None, None, Response({'detail': '插件不存在或已下架'}, status=404)
    tenant_plugin = services.get_tenant_plugin(tenant, plugin)
    return tenant, plugin, tenant_plugin, None


def _respond(plugin, tenant_plugin):
    return Response(_market_item(plugin, tenant_plugin, services.platform_config_ready(plugin)))


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission(MARKET_PERMISSION)
def market_list(request):
    tenant = _tenant(request)
    if tenant is None:
        return Response({'detail': '无法识别租户'}, status=400)
    existing = {
        item.plugin_id: item
        for item in TenantPlugin.objects.filter(tenant=tenant).select_related('plugin')
    }
    plugins = ServicePlugin.objects.filter(is_active=True).order_by('sort', 'id')
    results = [
        _market_item(plugin, existing.get(plugin.id), services.platform_config_ready(plugin))
        for plugin in plugins
    ]
    return Response({'count': len(results), 'results': results})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission(MARKET_PERMISSION)
def market_detail(request, code):
    _, plugin, tenant_plugin, error = _load(request, code)
    if error:
        return error
    return _respond(plugin, tenant_plugin)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission(MARKET_PERMISSION)
def market_apply(request, code):
    tenant, plugin, _, error = _load(request, code)
    if error:
        return error
    credential_mode = request.data.get('credential_mode') or None
    note = str(request.data.get('note') or '').strip()
    try:
        tenant_plugin = services.apply_plugin(tenant, plugin, credential_mode=credential_mode, note=note)
    except ServicePluginError as exc:
        return Response({'detail': str(exc)}, status=400)
    return _respond(plugin, tenant_plugin)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission(MARKET_PERMISSION)
def market_config(request, code):
    _, plugin, tenant_plugin, error = _load(request, code)
    if error:
        return error
    if tenant_plugin is None:
        return Response({'detail': '请先申请开通该插件'}, status=400)
    if tenant_plugin.status == TenantPlugin.Status.REJECTED:
        return Response({'detail': '申请已驳回，请重新申请后再配置'}, status=400)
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
    return _respond(plugin, tenant_plugin)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission(MARKET_PERMISSION)
def market_toggle(request, code):
    _, plugin, tenant_plugin, error = _load(request, code)
    if error:
        return error
    if tenant_plugin is None:
        return Response({'detail': '请先申请开通该插件'}, status=400)
    enabled = request.data.get('enabled')
    if not isinstance(enabled, bool):
        return Response({'detail': 'enabled 需为布尔值'}, status=400)
    try:
        services.set_activation_enabled(tenant_plugin, enabled)
    except ServicePluginError as exc:
        return Response({'detail': str(exc)}, status=400)
    return _respond(plugin, tenant_plugin)
