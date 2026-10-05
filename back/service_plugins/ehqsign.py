"""大鸿签电子签直连（PLG-5）：电子合同签署接口封装（租户自有账号）。

- 生产路径唯一出口；DEBUG/TESTING 的确定性 mock 由适配器承担（不发网络请求）；
- 标准库 urllib 实现：access_token 鉴权（按 app_id+secret 缓存至过期）+ 合同创建/查询/撤销；
- 签名：参数按字典序拼接 + &key=<app_secret> 的 MD5（大写），与回调回执互验；
- 网关地址可用 settings.EHQSIGN_GATEWAY 覆盖（默认生产网关）；
- 网络/签名/回执异常统一转 ServicePluginError，由调用链转 400。

说明：接口路径与字段按大鸿签开放平台公开约定实现，上线前需拿租户账号文档逐项复核。
"""
import hashlib
import json
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings

from .protocol import ServicePluginError

DEFAULT_GATEWAY = 'https://openapi.ehqsign.com/api'
TIMEOUT = 15
_TOKEN_SKEW = 60  # 提前 60 秒判过期

_tokens = {}


def gateway_url():
    return (getattr(settings, 'EHQSIGN_GATEWAY', '') or DEFAULT_GATEWAY).rstrip('/')


def sign_params(params, secret):
    """MD5 签名（大写）：参数按字典序 k=v&...&key=<secret>。"""
    items = sorted(
        (str(k), str(v)) for k, v in params.items()
        if k != 'sign' and v not in (None, '')
    )
    payload = '&'.join(f'{k}={v}' for k, v in items) + f'&key={secret}'
    return hashlib.md5(payload.encode('utf-8')).hexdigest().upper()


def verify_sign(params, secret):
    provided = str(params.get('sign') or '').upper()
    return bool(provided) and provided == sign_params(params, secret)


def _post(path, body):
    request = Request(
        f'{gateway_url()}{path}',
        data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        method='POST',
        headers={'Content-Type': 'application/json; charset=utf-8'},
    )
    try:
        response = urlopen(request, timeout=TIMEOUT)
    except HTTPError as exc:
        detail = ''
        try:
            detail = exc.read().decode('utf-8', errors='ignore')[:200]
        except Exception:
            detail = ''
        raise ServicePluginError(f'大鸿签调用失败：HTTP {exc.code} {detail}') from exc
    except Exception as exc:
        raise ServicePluginError(f'大鸿签调用失败：{exc}') from exc
    try:
        data = json.loads(response.read().decode('utf-8') or '{}')
    except ValueError as exc:
        raise ServicePluginError('大鸿签回执解析失败') from exc
    if str(data.get('code')) not in ('0', '0000'):
        raise ServicePluginError(f'大鸿签错误：{data.get("code")} {data.get("msg") or ""}'.strip())
    return data.get('data') or {}


def get_access_token(app_id, app_secret):
    """access_token 缓存获取（按 app_id+secret 哈希隔离，过期提前刷新）。"""
    key = hashlib.sha256(f'{app_id}:{app_secret}'.encode('utf-8')).hexdigest()
    cached = _tokens.get(key)
    now = time.time()
    if cached and cached[1] > now + _TOKEN_SKEW:
        return cached[0]
    if not app_id or not app_secret:
        raise ServicePluginError('未配置大鸿签凭证（app_id / app_secret）')
    body = {'app_id': app_id, 'timestamp': int(now)}
    body['sign'] = sign_params(body, app_secret)
    data = _post('/auth/token', body)
    token = data.get('access_token') or ''
    if not token:
        raise ServicePluginError('大鸿签未返回 access_token')
    expires_in = int(data.get('expires_in') or 7200)
    _tokens[key] = (token, now + expires_in)
    return token


def _authed_post(path, params, app_id, app_secret):
    token = get_access_token(app_id, app_secret)
    body = dict(params)
    body['access_token'] = token
    body['timestamp'] = int(time.time())
    body['sign'] = sign_params(body, app_secret)
    return _post(path, body)


def create_contract(*, app_id, app_secret, title, order_no, signer_name, signer_phone, notify_url=''):
    """创建签署合同。返回 {contract_no, sign_url, status}。"""
    return _authed_post('/contract/create', {
        'title': title[:127],
        'order_no': order_no,
        'signer_name': signer_name,
        'signer_phone': signer_phone,
        'notify_url': notify_url,
    }, app_id, app_secret)


def query_contract(*, app_id, app_secret, contract_no):
    """查询合同状态。返回 {contract_no, status, sign_url, signed_at}。"""
    return _authed_post('/contract/query', {
        'contract_no': contract_no,
    }, app_id, app_secret)


def revoke_contract(*, app_id, app_secret, contract_no):
    """撤销合同（仅签署中）。返回 {contract_no, status}。"""
    return _authed_post('/contract/revoke', {
        'contract_no': contract_no,
    }, app_id, app_secret)
