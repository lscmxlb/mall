"""阿里云 OSS 直连（PLG-4）：PUT Object 封装，凭证由适配器按模式提供。

- 生产路径唯一出口；DEBUG/TESTING 的确定性 mock 由适配器承担（不发网络请求）；
- 采用 OSS V1 签名（HMAC-SHA1），标准库实现，不引入新依赖；
- 网络/签名/回执异常统一转 ServicePluginError，由调用链转 400。
"""
import base64
import hashlib
import hmac
from email.utils import formatdate
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .protocol import ServicePluginError

TIMEOUT = 15


def _normalize_endpoint(endpoint):
    """endpoint → host（去 scheme/路径，允许已带 bucket 前缀）。"""
    host = (endpoint or '').strip().rstrip('/')
    for scheme in ('https://', 'http://'):
        if host.startswith(scheme):
            host = host[len(scheme):]
    return host


def _object_url(bucket, endpoint, key):
    host = _normalize_endpoint(endpoint)
    if not host.startswith(f'{bucket}.'):
        host = f'{bucket}.{host}'
    return f'https://{host}/{quote(key)}'


def put_object(*, access_key_id, access_key_secret, bucket, endpoint, key, content, content_type):
    """上传对象。成功返回 {url, etag}。"""
    method = 'PUT'
    date = formatdate(usegmt=True)
    canonical_resource = f'/{bucket}/{key}'
    string_to_sign = f'{method}\n\n{content_type}\n{date}\n{canonical_resource}'
    signature = base64.b64encode(
        hmac.new(access_key_secret.encode('utf-8'), string_to_sign.encode('utf-8'), hashlib.sha1).digest()
    ).decode('utf-8')
    request = Request(
        _object_url(bucket, endpoint, key),
        data=content,
        method=method,
        headers={
            'Date': date,
            'Content-Type': content_type,
            'Authorization': f'OSS {access_key_id}:{signature}',
        },
    )
    try:
        response = urlopen(request, timeout=TIMEOUT)
    except HTTPError as exc:
        detail = ''
        try:
            detail = exc.read().decode('utf-8', errors='ignore')[:200]
        except Exception:
            detail = ''
        raise ServicePluginError(f'阿里云 OSS 上传失败：HTTP {exc.code} {detail}') from exc
    except Exception as exc:
        raise ServicePluginError(f'阿里云 OSS 调用失败：{exc}') from exc
    if response.status not in (200, 201):
        raise ServicePluginError(f'阿里云 OSS 上传失败：HTTP {response.status}')
    return {
        'url': _object_url(bucket, endpoint, key),
        'etag': (response.headers.get('ETag') or '').strip('"'),
        'request_id': response.headers.get('x-oss-request-id') or '',
    }
