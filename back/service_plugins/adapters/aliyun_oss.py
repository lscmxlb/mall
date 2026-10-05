"""阿里云 OSS 插件适配器（PLG-4）：双凭证模式（平台共享 / 租户自有）。

- invoke：upload（文件字节直传对象存储，返回 {key, url}）；
- 无 callback：上传为同步调用，无外部异步通知；
- 调试规则：DEBUG/TESTING 下确定性 mock（对象键 mock_oss_ 前缀、域名 mock.oss.local），生产真实调用 OSS；
- 对象键：租户配置 path_prefix 优先；平台共享模式缺省按 tenants/<租户编码>/ 隔离。
"""
import re
import uuid

from .. import aliyunoss
from ..models import CredentialMode
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin
from ..services import platform_config

MOCK_URL_PREFIX = 'https://mock.oss.local/'
MOCK_KEY_MARK = 'mock_oss_'
_UNSAFE_CHARS = re.compile(r'[^0-9A-Za-z._-]+')


def _sanitize(filename):
    name = (filename or '').replace('\\', '/').rsplit('/', 1)[-1]
    cleaned = _UNSAFE_CHARS.sub('_', name).strip('._')
    return cleaned[:120] or 'upload'


@register_plugin
class AliyunOssAdapter(PluginAdapter):
    code = 'aliyun_oss'

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'upload':
            return self._upload(tenant_plugin, payload, config)
        raise ServicePluginError(f'阿里云 OSS 插件不支持操作：{action}')

    def _prefix(self, tenant_plugin, config):
        prefix = (config.get('path_prefix') or '').strip()
        if prefix:
            return prefix if prefix.endswith('/') else f'{prefix}/'
        if tenant_plugin.credential_mode == CredentialMode.PLATFORM_PROVIDER:
            code = getattr(getattr(tenant_plugin, 'tenant', None), 'code', '') or ''
            return f'tenants/{code}/' if code else 'tenants/'
        return ''

    def _storage(self, tenant_plugin, config):
        """返回 (access_key_id, access_key_secret, bucket, endpoint)。"""
        cfg = platform_config(tenant_plugin.plugin) if tenant_plugin.credential_mode == CredentialMode.PLATFORM_PROVIDER else config
        return (
            (cfg.get('access_key_id') or '').strip(),
            (cfg.get('access_key_secret') or '').strip(),
            (cfg.get('bucket') or '').strip(),
            (cfg.get('endpoint') or '').strip(),
        )

    def _upload(self, tenant_plugin, payload, config):
        raw_name = str(payload.get('filename') or '').strip()
        if not raw_name:
            raise ServicePluginError('上传参数不完整（filename）')
        content = payload.get('content')
        if not isinstance(content, (bytes, bytearray)) or not content:
            raise ServicePluginError('上传参数不完整（content）')
        content_type = (payload.get('content_type') or '').strip() or 'application/octet-stream'
        filename = _sanitize(raw_name)
        prefix = self._prefix(tenant_plugin, config)

        if debug_fallback_enabled():
            key = f'{prefix}{MOCK_KEY_MARK}{filename}'
            return {'key': key, 'url': f'{MOCK_URL_PREFIX}{key}', 'debug': True}

        suffix = f'.{filename.rsplit(".", 1)[-1]}' if '.' in filename else ''
        key = f'{prefix}{uuid.uuid4().hex}{suffix}'
        access_key_id, access_key_secret, bucket, endpoint = self._storage(tenant_plugin, config)
        if not all((access_key_id, access_key_secret, bucket, endpoint)):
            raise ServicePluginError('存储凭证未配置（access_key_id / access_key_secret / bucket / endpoint）')
        result = aliyunoss.put_object(
            access_key_id=access_key_id,
            access_key_secret=access_key_secret,
            bucket=bucket,
            endpoint=endpoint,
            key=key,
            content=bytes(content),
            content_type=content_type,
        )
        return {'key': key, 'url': result['url'], 'etag': result.get('etag', ''), 'debug': False}
