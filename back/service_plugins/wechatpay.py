"""微信支付 v3 服务商模式客户端封装（PLG-2）。

不经 SDK 的 WeChatPay 高层封装（其 pay() 强制 sp_appid，与服务商+子商户模型不符），
直接基于 wechatpayv3.core.Core 直发 /v3/pay/partner/* 与 /v3/refund/* 请求。

约定：
- 平台证书由 SDK 自动下载并缓存在 back/var/wechatpay_certs/<mch_id>/，Core 实例按凭证哈希
  进程内缓存（TTL 6 小时），避免每次调用重复初始化/下载证书；
- 所有非 2xx 响应统一转 ServicePluginError（携带微信返回码与描述）；
- 本模块不做调试 mock（mock 由适配器 wechat_pay 决定，真实凭证才走到这里）。
"""
import hashlib
import json
import os
import secrets
import threading
import time

from django.conf import settings
from wechatpayv3.core import Core
from wechatpayv3.type import RequestType

from .protocol import ServicePluginError

_CORE_TTL_SECONDS = 6 * 3600
_CORE_CACHE = {}
_CORE_LOCK = threading.Lock()


def _normalize_private_key(raw):
    """容忍粘贴时的字面 \\n，SDK 只负责补 PEM 头尾。"""
    return (raw or '').replace('\\n', '\n').strip()


def _cert_dir(mch_id):
    return os.path.join(settings.BASE_DIR, 'var', 'wechatpay_certs', mch_id)


def _build_core(mch_id, cert_serial_no, private_key, apiv3_key):
    try:
        return Core(
            mchid=mch_id,
            cert_serial_no=cert_serial_no,
            private_key=_normalize_private_key(private_key),
            apiv3_key=apiv3_key,
            cert_dir=_cert_dir(mch_id),
            timeout=10,
        )
    except Exception as exc:
        raise ServicePluginError(f'微信支付初始化失败（平台证书下载/私钥校验）：{exc}') from exc


def get_partner_core(*, mch_id, cert_serial_no, private_key, apiv3_key):
    """按凭证指纹缓存 Core（内含敏感材料，仅供请求构造方持有）。"""
    digest = hashlib.sha256(
        '\x1f'.join([mch_id, cert_serial_no, private_key, apiv3_key]).encode('utf-8')
    ).hexdigest()[:16]
    now = time.time()
    with _CORE_LOCK:
        cached = _CORE_CACHE.get(digest)
        if cached and cached[0] > now:
            return cached[1]
    core = _build_core(mch_id, cert_serial_no, private_key, apiv3_key)
    with _CORE_LOCK:
        _CORE_CACHE[digest] = (now + _CORE_TTL_SECONDS, core)
    return core


def _call(core, path, method=RequestType.GET, data=None):
    try:
        status, text = core.request(path, method, data=data)
    except ServicePluginError:
        raise
    except Exception as exc:
        raise ServicePluginError(f'微信支付请求异常：{exc}') from exc
    if isinstance(text, bytes):
        text = text.decode('utf-8', 'replace')
    if 200 <= status < 300:
        if not text:
            return {}
        try:
            return json.loads(text)
        except ValueError as exc:
            raise ServicePluginError('微信支付返回解析失败') from exc
    message = ''
    try:
        payload = json.loads(text)
        message = payload.get('message') or payload.get('code') or ''
    except ValueError:
        message = str(text)[:200]
    raise ServicePluginError(f'微信支付接口失败（HTTP {status}）：{message}')


def partner_jsapi_prepay(core, *, sp_mchid, sub_mchid, sub_appid, out_trade_no,
                         amount_fen, description, notify_url, openid):
    """服务商 JSAPI 下单，返回 prepay_id。openid 须为 sub_appid 体系下的 sub_openid。"""
    if not openid:
        raise ServicePluginError('缺少支付人 openid（用户未绑定微信）')
    data = {
        'sp_mchid': sp_mchid,
        'sub_mchid': sub_mchid,
        'out_trade_no': out_trade_no,
        'description': description,
        'notify_url': notify_url,
        'amount': {'total': int(amount_fen), 'currency': 'CNY'},
        'payer': {'sub_openid': openid},
    }
    if sub_appid:
        data['sub_appid'] = sub_appid
    resp = _call(core, '/v3/pay/partner/transactions/jsapi', RequestType.POST, data)
    prepay_id = resp.get('prepay_id')
    if not prepay_id:
        raise ServicePluginError('微信支付下单未返回 prepay_id')
    return prepay_id


def partner_h5_prepay(core, *, sp_mchid, sub_mchid, sub_appid, out_trade_no,
                      amount_fen, description, notify_url, client_ip):
    """服务商 H5 下单，返回 h5_url（需跳转微信完成支付）。"""
    data = {
        'sp_mchid': sp_mchid,
        'sub_mchid': sub_mchid,
        'out_trade_no': out_trade_no,
        'description': description,
        'notify_url': notify_url,
        'amount': {'total': int(amount_fen), 'currency': 'CNY'},
        'scene_info': {
            'payer_client_ip': client_ip or '127.0.0.1',
            'h5_info': {'type': 'Wap'},
        },
    }
    if sub_appid:
        data['sub_appid'] = sub_appid
    resp = _call(core, '/v3/pay/partner/transactions/h5', RequestType.POST, data)
    h5_url = resp.get('h5_url')
    if not h5_url:
        raise ServicePluginError('微信支付 H5 下单未返回 h5_url')
    return h5_url


def jsapi_pay_params(core, appid, prepay_id):
    """构造小程序/JSAPI 调起参数（paySign 用调起方 appid 签名）。"""
    timestamp = str(int(time.time()))
    nonce = secrets.token_hex(16)
    package = f'prepay_id={prepay_id}'
    pay_sign = core.sign([appid, timestamp, nonce, package])
    return {
        'appId': appid,
        'timeStamp': timestamp,
        'nonceStr': nonce,
        'package': package,
        'signType': 'RSA',
        'paySign': pay_sign,
    }


def partner_query_order(core, *, sp_mchid, sub_mchid, out_trade_no):
    """查单：返回微信交易对象（含 trade_state / transaction_id / amount）。"""
    path = (
        f'/v3/pay/partner/transactions/out-trade-no/{out_trade_no}'
        f'?sp_mchid={sp_mchid}&sub_mchid={sub_mchid}'
    )
    return _call(core, path, RequestType.GET)


def partner_refund(core, *, sub_mchid, out_trade_no, out_refund_no,
                   amount_fen, refund_fen, reason='', notify_url=''):
    """服务商退款（全额或部分），返回微信退款单对象。"""
    data = {
        'sub_mchid': sub_mchid,
        'out_trade_no': out_trade_no,
        'out_refund_no': out_refund_no,
        'amount': {
            'refund': int(refund_fen),
            'total': int(amount_fen),
            'currency': 'CNY',
        },
    }
    if reason:
        data['reason'] = reason[:80]
    if notify_url:
        data['notify_url'] = notify_url
    return _call(core, '/v3/refund/domestic/refunds', RequestType.POST, data)


def verify_callback(core, headers, body):
    """验签并解密回调；验签失败返回 None，载荷结构异常抛 ServicePluginError。"""
    try:
        return core.callback(headers, body)
    except Exception as exc:
        raise ServicePluginError(f'微信支付回调处理失败：{exc}') from exc
