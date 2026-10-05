"""阿里云短信插件适配器（PLG-3）：双凭证模式（平台服务商 / 租户自有）。

- invoke：send（验证码/通知短信，phones 支持单个/列表/逗号串，模板参数为对象）；
- 无 callback：短信为同步回执，无外部异步通知；
- 调试规则：DEBUG/TESTING 下确定性 mock（message_ids 前缀 mock_sms_），生产真实调用 SDK。
"""
from .. import aliyunsms
from ..models import CredentialMode
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin
from ..services import platform_config

MOCK_MSG_PREFIX = 'mock_sms_'


@register_plugin
class AliyunSmsAdapter(PluginAdapter):
    code = 'aliyun_sms'

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'send':
            return self._send(tenant_plugin, payload, config)
        raise ServicePluginError(f'阿里云短信插件不支持操作：{action}')

    def _credentials(self, tenant_plugin, config):
        if tenant_plugin.credential_mode == CredentialMode.PLATFORM_PROVIDER:
            cfg = platform_config(tenant_plugin.plugin)
            return (cfg.get('access_key_id') or '').strip(), (cfg.get('access_key_secret') or '').strip()
        return (config.get('access_key_id') or '').strip(), (config.get('access_key_secret') or '').strip()

    def _send(self, tenant_plugin, payload, config):
        phones = payload.get('phones') or []
        if isinstance(phones, (list, tuple, set)):
            phone_numbers = ','.join(str(p).strip() for p in phones if str(p).strip())
        else:
            phone_numbers = str(phones).strip()
        if not phone_numbers:
            raise ServicePluginError('发送参数不完整（phones）')
        sign_name = (payload.get('sign_name') or config.get('sign_name') or '').strip()
        if not sign_name:
            raise ServicePluginError('未配置短信签名（sign_name）')
        template_code = (payload.get('template_code') or config.get('template_code') or '').strip()
        if not template_code:
            raise ServicePluginError('未配置短信模板（template_code）')
        params = payload.get('params') or {}
        if not isinstance(params, dict):
            raise ServicePluginError('短信模板参数需为对象（params）')

        if debug_fallback_enabled():
            message_ids = [f'{MOCK_MSG_PREFIX}{phone}' for phone in phone_numbers.split(',')]
            return {'message_ids': message_ids, 'phone_numbers': phone_numbers, 'debug': True}

        access_key_id, access_key_secret = self._credentials(tenant_plugin, config)
        if not access_key_id or not access_key_secret:
            raise ServicePluginError('短信凭证未配置（access_key_id / access_key_secret）')
        result = aliyunsms.send_sms(
            access_key_id=access_key_id,
            access_key_secret=access_key_secret,
            phone_numbers=phone_numbers,
            sign_name=sign_name,
            template_code=template_code,
            template_param=params,
        )
        return {
            'message_ids': [result['biz_id']] if result['biz_id'] else [],
            'biz_id': result['biz_id'],
            'request_id': result['request_id'],
            'phone_numbers': phone_numbers,
            'debug': False,
        }
