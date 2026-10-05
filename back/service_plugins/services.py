"""插件层服务：状态机、加密配置读写、调用分发、回调路由与留痕。

约定：
- 密文字段经 tenants.security（Fernet，密钥派生自 DJANGO_SECRET_KEY）加密后入库；
- 控制台回显一律掩码为 ******，提交 ****** 表示保持原值，空串表示清空；
- 启用前置条件：config_ready（platform_provider 模式需平台侧与租户侧同时就绪）。
"""
from django.utils import timezone

from tenants.security import decrypt_secret, encrypt_secret

from .models import CredentialMode, PluginCallbackLog, ServicePlugin, TenantPlugin
from .protocol import ServicePluginError, debug_fallback_enabled, get_adapter

MASK_VALUE = '******'
_RAW_BODY_LIMIT = 4096
_RESULT_LIMIT = 2000


# ---------------------------------------------------------------------------
# 配置读写（加密 / 掩码 / 就绪检查）
# ---------------------------------------------------------------------------

def _decrypt_config(values, secret_keys):
    result = {}
    for key in secret_keys:
        raw = values.get(key, '')
        result[key] = decrypt_secret(raw) if raw else ''
    return result


def tenant_config(tenant_plugin):
    """解密后的租户配置（仅供适配器调用链使用，不得回显控制台）。"""
    plugin = tenant_plugin.plugin
    config = dict(tenant_plugin.config or {})
    for field in plugin.tenant_schema_fields:
        key = field['key']
        config.setdefault(key, '')
    config.update(_decrypt_config(config, plugin.secret_keys))
    return config


def platform_config(plugin):
    """解密后的平台侧配置（platform_provider 模式凭证）。"""
    config = dict(plugin.platform_config or {})
    for field in plugin.platform_schema_fields:
        config.setdefault(field['key'], '')
    config.update(_decrypt_config(config, plugin.platform_secret_keys))
    return config


def _mask(plugin, values, platform=False):
    fields = plugin.platform_schema_fields if platform else plugin.tenant_schema_fields
    secret_keys = plugin.platform_secret_keys if platform else plugin.secret_keys
    values = values or {}
    masked = {}
    for field in fields:
        key = field['key']
        value = values.get(key, '')
        masked[key] = (MASK_VALUE if value else '') if key in secret_keys else (value or '')
    return masked


def mask_tenant_config(tenant_plugin):
    return _mask(tenant_plugin.plugin, tenant_plugin.config)


def mask_platform_config(plugin):
    return _mask(plugin, plugin.platform_config, platform=True)


def _write_config(plugin, current, data, clear_secrets, platform=False):
    """写入配置：仅接受 Schema 字段；密文字段加密；****** 视为保持原值；空串清空。"""
    fields = plugin.platform_schema_fields if platform else plugin.tenant_schema_fields
    secret_keys = plugin.platform_secret_keys if platform else plugin.secret_keys
    allowed = {field['key'] for field in fields}
    updated = dict(current or {})
    for key, raw in (data or {}).items():
        if key not in allowed:
            raise ServicePluginError(f'未知配置项：{key}')
        value = '' if raw is None else str(raw).strip()
        if key in secret_keys:
            if value == MASK_VALUE:
                continue
            updated[key] = encrypt_secret(value)
        else:
            updated[key] = value
    for key in (clear_secrets or []):
        if key not in allowed:
            raise ServicePluginError(f'未知配置项：{key}')
        updated[key] = ''
    return updated


def set_tenant_config(tenant_plugin, data, clear_secrets=None):
    tenant_plugin.config = _write_config(tenant_plugin.plugin, tenant_plugin.config, data, clear_secrets)
    tenant_plugin.save(update_fields=['config', 'updated_at'])


def set_platform_config(plugin, data, clear_secrets=None):
    plugin.platform_config = _write_config(
        plugin, plugin.platform_config, data, clear_secrets, platform=True,
    )
    plugin.save(update_fields=['platform_config', 'updated_at'])


def _required_tenant_keys(tenant_plugin):
    """模式感知的租户侧必填键：字段可声明 modes 列表，仅对匹配当前凭证模式的字段生效。"""
    mode = tenant_plugin.credential_mode
    keys = []
    for field in tenant_plugin.plugin.tenant_schema_fields:
        modes = field.get('modes')
        if modes and mode not in modes:
            continue
        if field.get('required', True):
            keys.append(field['key'])
    return keys


def missing_config_keys(tenant_plugin):
    """未就绪配置项清单（tenant: 前缀租户侧 / platform: 前缀平台侧）。"""
    plugin = tenant_plugin.plugin
    missing = [f'tenant:{key}' for key in _required_tenant_keys(tenant_plugin) if not (tenant_plugin.config or {}).get(key)]
    if tenant_plugin.credential_mode == CredentialMode.PLATFORM_PROVIDER:
        missing += [f'platform:{key}' for key in plugin.platform_required_keys if not (plugin.platform_config or {}).get(key)]
    return missing


def config_ready(tenant_plugin):
    return not missing_config_keys(tenant_plugin)


def platform_config_ready(plugin):
    return all((plugin.platform_config or {}).get(key) for key in plugin.platform_required_keys)


# ---------------------------------------------------------------------------
# 开通状态机：未开通 → 申请 → 通过/驳回 → 启用/停用
# ---------------------------------------------------------------------------

def get_tenant_plugin(tenant, plugin):
    return TenantPlugin.objects.filter(tenant=tenant, plugin=plugin).first()


def tenant_plugin_status(tenant, plugin_code):
    """租户插件开通状态字符串；未申请或未识别租户返回 None。"""
    if tenant is None:
        return None
    return (
        TenantPlugin.objects.filter(tenant=tenant, plugin__code=plugin_code)
        .values_list('status', flat=True)
        .first()
    )


def apply_plugin(tenant, plugin, credential_mode=None, note=''):
    if not plugin.is_active:
        raise ServicePluginError('该插件已停用，暂不可申请')
    modes = list(plugin.credential_modes or [])
    mode = credential_mode or (modes[0] if modes else CredentialMode.TENANT_OWN)
    if mode not in modes:
        raise ServicePluginError(f'凭证模式需为：{"/".join(modes) or "未定义"}')
    tenant_plugin = get_tenant_plugin(tenant, plugin)
    if tenant_plugin is None:
        return TenantPlugin.objects.create(
            tenant=tenant, plugin=plugin, status=TenantPlugin.Status.APPLIED,
            credential_mode=mode, apply_note=note, applied_at=timezone.now(),
        )
    if tenant_plugin.status in (
        TenantPlugin.Status.APPLIED, TenantPlugin.Status.APPROVED, TenantPlugin.Status.ENABLED,
    ):
        raise ServicePluginError('已申请或已开通，请勿重复申请')
    tenant_plugin.status = TenantPlugin.Status.APPLIED
    tenant_plugin.credential_mode = mode
    tenant_plugin.apply_note = note
    tenant_plugin.review_note = ''
    tenant_plugin.approved_at = None
    tenant_plugin.applied_at = timezone.now()
    tenant_plugin.save(update_fields=[
        'status', 'credential_mode', 'apply_note', 'review_note', 'approved_at', 'applied_at', 'updated_at',
    ])
    return tenant_plugin


def approve_plugin(tenant_plugin, note=''):
    if tenant_plugin.status != TenantPlugin.Status.APPLIED:
        raise ServicePluginError('仅待审核的申请可通过')
    tenant_plugin.status = TenantPlugin.Status.APPROVED
    tenant_plugin.review_note = note
    tenant_plugin.approved_at = timezone.now()
    tenant_plugin.save(update_fields=['status', 'review_note', 'approved_at', 'updated_at'])
    return tenant_plugin


def reject_plugin(tenant_plugin, note=''):
    if tenant_plugin.status != TenantPlugin.Status.APPLIED:
        raise ServicePluginError('仅待审核的申请可驳回')
    tenant_plugin.status = TenantPlugin.Status.REJECTED
    tenant_plugin.review_note = note
    tenant_plugin.save(update_fields=['status', 'review_note', 'updated_at'])
    return tenant_plugin


def set_activation_enabled(tenant_plugin, enabled):
    if enabled:
        if tenant_plugin.status not in (TenantPlugin.Status.APPROVED, TenantPlugin.Status.DISABLED):
            raise ServicePluginError('需审核通过后方可启用')
        if not tenant_plugin.plugin.is_active:
            raise ServicePluginError('该插件已停用，暂不可启用')
        missing = missing_config_keys(tenant_plugin)
        if missing:
            raise ServicePluginError(f'配置未完成：{", ".join(missing)}')
        tenant_plugin.status = TenantPlugin.Status.ENABLED
    else:
        if tenant_plugin.status != TenantPlugin.Status.ENABLED:
            raise ServicePluginError('当前未启用，无需停用')
        tenant_plugin.status = TenantPlugin.Status.DISABLED
    tenant_plugin.save(update_fields=['status', 'updated_at'])
    return tenant_plugin


# ---------------------------------------------------------------------------
# 调用分发
# ---------------------------------------------------------------------------

def invoke_plugin(tenant, plugin_code, action, payload=None):
    """租户侧业务调用统一入口：校验开通状态后交给适配器。"""
    plugin = ServicePlugin.objects.filter(code=plugin_code).first()
    if plugin is None or not plugin.is_active:
        raise ServicePluginError(f'插件未注册或已停用：{plugin_code}')
    tenant_plugin = get_tenant_plugin(tenant, plugin)
    if tenant_plugin is None or tenant_plugin.status != TenantPlugin.Status.ENABLED:
        raise ServicePluginError(f'租户未开通插件：{plugin_code}')
    adapter = get_adapter(plugin_code)
    if adapter is None:
        if debug_fallback_enabled():
            return {'debug': True, 'plugin': plugin_code, 'action': action, 'payload': payload or {}}
        raise ServicePluginError(f'插件适配器未接入：{plugin_code}')
    return adapter.invoke(tenant_plugin, action, payload or {}, config=tenant_config(tenant_plugin))


# ---------------------------------------------------------------------------
# 回调路由与留痕
# ---------------------------------------------------------------------------

def _log_callback(request, tenant, plugin_code, success, result):
    try:
        raw_body = request.body.decode('utf-8', 'replace')[:_RAW_BODY_LIMIT]
    except Exception:
        raw_body = ''
    try:
        domain = request.get_host().lower().split(':')[0]
    except Exception:
        domain = ''
    PluginCallbackLog.objects.create(
        tenant=tenant,
        tenant_code=tenant.code if tenant else '',
        plugin_code=plugin_code,
        domain=domain,
        raw_body=raw_body,
        remote_ip=request.META.get('REMOTE_ADDR', ''),
        success=success,
        result=str(result)[:_RESULT_LIMIT],
    )


def dispatch_callback(plugin_code, request):
    """外部回调统一入口：识别租户与插件 → 校验开通 → 适配器处理，全程留痕。

    返回 (payload, http_status)。守卫顺序：未识别租户/插件未注册/租户未开通/适配器未接入 → 404；
    适配器业务失败（ServicePluginError）→ 400；成功 → 200。
    """
    tenant = getattr(request, 'tenant', None)
    if tenant is None:
        _log_callback(request, None, plugin_code, False, '未识别租户（域名未绑定）')
        return {'detail': '未识别租户（域名未绑定）'}, 404
    plugin = ServicePlugin.objects.filter(code=plugin_code, is_active=True).first()
    if plugin is None:
        _log_callback(request, tenant, plugin_code, False, '插件未注册')
        return {'detail': '插件未注册'}, 404
    tenant_plugin = get_tenant_plugin(tenant, plugin)
    if tenant_plugin is None or tenant_plugin.status != TenantPlugin.Status.ENABLED:
        _log_callback(request, tenant, plugin_code, False, '租户未开通该插件')
        return {'detail': '租户未开通该插件'}, 404
    adapter = get_adapter(plugin_code)
    if adapter is None:
        _log_callback(request, tenant, plugin_code, False, '插件适配器未接入')
        return {'detail': '插件适配器未接入'}, 404
    try:
        result = adapter.callback(tenant_plugin, request)
    except ServicePluginError as exc:
        _log_callback(request, tenant, plugin_code, False, f'处理失败：{exc}')
        return {'detail': str(exc)}, 400
    _log_callback(request, tenant, plugin_code, True, result)
    return {'detail': 'ok', 'result': result}, 200
