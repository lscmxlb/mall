"""短信网关：通知/认证场景与 service_plugins 阿里云短信插件（PLG-3）的桥接层。

- 插件启用（TenantPlugin.status == enabled）时走插件通道（双凭证模式）；发送失败抛
  ServicePluginError 并留失败日志（不静默回退旧通道，避免双发）；
- 未启用返回 None，调用方回退旧通道（notifications/sms_service.py），保持既有行为；
- request.tenant 由 TenantRoutingMiddleware 注入；无租户上下文视为未启用。
"""
import json

from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status

PLUGIN_CODE = 'aliyun_sms'


def plugin_enabled(tenant):
    return tenant_plugin_status(tenant, PLUGIN_CODE) == TenantPlugin.Status.ENABLED


def _content(template, params):
    if template == 'verify_code':
        return f'您的验证码是：{params.get("code", "")}，有效期5分钟'
    return json.dumps(params, ensure_ascii=False) if params else ''


def _log(phone, template, params, success, message_ids=None, error=''):
    from notifications.models import SMSLog

    message_ids = message_ids or []
    SMSLog.objects.create(
        phone=phone,
        template=template,
        content=_content(template, params),
        params=params or {},
        status='success' if success else 'failed',
        provider=PLUGIN_CODE,
        provider_msg_id=(message_ids[0] if message_ids else '')[:100],
        error_msg=error,
    )


def send_sms(tenant, phone, params=None, template_code='', template='custom'):
    """经插件发送短信；未启用返回 None；启用后失败抛 ServicePluginError（留失败日志）。"""
    if not plugin_enabled(tenant):
        return None
    params = params or {}
    try:
        result = invoke_plugin(tenant, PLUGIN_CODE, 'send', {
            'phones': phone,
            'template_code': template_code,
            'params': params,
        })
    except ServicePluginError as exc:
        _log(phone, template, params, success=False, error=str(exc))
        raise
    _log(phone, template, params, success=True, message_ids=result.get('message_ids') or [])
    return result


def send_verify_code(tenant, phone, code):
    """验证码快捷发送（模板参数 {'code': ...}）。未启用返回 None。"""
    return send_sms(tenant, phone, {'code': code}, template='verify_code')
