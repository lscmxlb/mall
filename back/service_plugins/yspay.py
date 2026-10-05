"""银盛支付直连（PLG-5）：聚合支付统一接口封装，凭证由适配器提供（租户自有模式）。

- 生产路径唯一出口；DEBUG/TESTING 的确定性 mock 由适配器承担（不发网络请求）；
- 标准库 urllib 实现（不引入新依赖）：下单/查单/退款三接口，JSON 交互；
- 签名：参数按字典序拼接 + &key=<商户密钥> 的 MD5（大写），与响应回执互验；
- 网关地址可用 settings.YSPAY_GATEWAY 覆盖（默认生产网关）；
- 网络/签名/回执异常统一转 ServicePluginError，由调用链转 400。

说明：接口路径与字段按银盛聚合支付公开约定实现，上线前需拿商户文档逐项复核。
"""
import hashlib
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings

from .protocol import ServicePluginError

DEFAULT_GATEWAY = 'https://openapi.yspay.com/gateway'
TIMEOUT = 15


def gateway_url():
    return (getattr(settings, 'YSPAY_GATEWAY', '') or DEFAULT_GATEWAY).rstrip('/')


# ----------------------------------------------------------------------
# 签名
# ----------------------------------------------------------------------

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


# ----------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------

def _post(path, params, secret):
    if not params.get('merchant_no'):
        raise ServicePluginError('未配置银盛支付商户号（merchant_no）')
    if not secret:
        raise ServicePluginError('未配置银盛支付商户密钥（secret）')
    body = dict(params)
    body['sign'] = sign_params(body, secret)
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
        raise ServicePluginError(f'银盛支付调用失败：HTTP {exc.code} {detail}') from exc
    except Exception as exc:
        raise ServicePluginError(f'银盛支付调用失败：{exc}') from exc
    try:
        data = json.loads(response.read().decode('utf-8') or '{}')
    except ValueError as exc:
        raise ServicePluginError('银盛支付回执解析失败') from exc
    if not verify_sign(data, secret):
        raise ServicePluginError('银盛支付回执验签失败')
    if str(data.get('code')) != '0000':
        raise ServicePluginError(f'银盛支付错误：{data.get("code")} {data.get("msg") or ""}'.strip())
    return data.get('data') or {}


# ----------------------------------------------------------------------
# 业务接口
# ----------------------------------------------------------------------

def unified_order(*, merchant_no, secret, out_trade_no, amount_fen, trade_type,
                  notify_url='', subject='', openid='', client_ip=''):
    """统一下单。trade_type：jsapi / h5。返回 {trade_no, pay_params|redirect_url}。"""
    return _post('/pay/unifiedorder', {
        'merchant_no': merchant_no,
        'out_trade_no': out_trade_no,
        'amount': int(amount_fen),
        'trade_type': trade_type,
        'subject': subject[:127],
        'notify_url': notify_url,
        'openid': openid,
        'client_ip': client_ip,
    }, secret)


def query_order(*, merchant_no, secret, out_trade_no):
    """查单。返回 {trade_no, trade_status, amount}。"""
    return _post('/pay/query', {
        'merchant_no': merchant_no,
        'out_trade_no': out_trade_no,
    }, secret)


def refund(*, merchant_no, secret, out_trade_no, out_refund_no, refund_fen, reason=''):
    """退款。返回 {refund_no, status}。"""
    return _post('/pay/refund', {
        'merchant_no': merchant_no,
        'out_trade_no': out_trade_no,
        'out_refund_no': out_refund_no,
        'refund_amount': int(refund_fen),
        'reason': (reason or '')[:127],
    }, secret)
