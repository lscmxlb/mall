"""
微信支付服务（v3 API）
- 从 batch.Config 表读取微信配置
- 配置齐全时调用真实微信 API
- 配置不全/DEBUG 模式下返回模拟参数
"""
import json
import time
import random
import string
import logging
from datetime import datetime

from django.conf import settings

from batch.models import Config

logger = logging.getLogger(__name__)


# ---------- 配置读取 ----------

_REQUIRED_KEYS = [
    'app_id', 'mch_id', 'api_v3_key',
    'serial_no', 'private_key', 'notify_url',
]


def _get_config(key: str) -> str:
    """从 Config 表读取微信配置"""
    try:
        config = Config.objects.get(key=f'wechat_{key}', group='payment')
        return config.value
    except Config.DoesNotExist:
        return ''


def _is_configured() -> bool:
    """检查微信支付配置是否齐全"""
    return all(bool(_get_config(k)) for k in _REQUIRED_KEYS)


def _build_client():
    """
    初始化 WeChatPay 客户端
    配置不全时返回 None
    """
    if not _is_configured():
        return None

    try:
        from wechatpayv3 import WeChatPay, WeChatPayType
    except ImportError:
        logger.warning('wechatpayv3 SDK 未安装')
        return None

    return WeChatPay(
        wechatpay_type=WeChatPayType.JSAPI,
        mchid=_get_config('mch_id'),
        private_key=_get_config('private_key'),
        cert_serial_no=_get_config('serial_no'),
        appid=_get_config('app_id'),
        apiv3_key=_get_config('api_v3_key'),
        notify_url=_get_config('notify_url'),
    )


# ---------- 模拟支付参数（开发模式） ----------

def _generate_mock_pay_sign() -> dict:
    """生成模拟的微信支付调起参数"""
    now = str(int(time.time()))
    nonce = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
    return {
        'appId': _get_config('app_id') or 'wx_mock_appid',
        'timeStamp': now,
        'nonceStr': nonce,
        'package': 'prepay_id=wx_mock_prepay_' + ''.join(random.choices(string.digits, k=24)),
        'signType': 'RSA',
        'paySign': 'mock_sign_' + ''.join(random.choices(string.ascii_letters + string.digits, k=16)),
    }


def _generate_mock_mweb_url(order_id: int, amount: float) -> str:
    """生成模拟的 H5 支付跳转链接"""
    # 开发模式：直接跳转确认支付页面
    return f'/h5/orders/{order_id}/pay-confirm?amount={amount}'


# ---------- 公开接口 ----------

class WechatPayService:
    """微信支付服务"""

    @staticmethod
    def jsapi_prepay(order) -> dict:
        """
        JSAPI 统一下单（微信内 H5 支付）
        :param order: Order 实例
        :return: 前端调起支付所需的 pay_params 字典
        """
        # 配置齐全且非 DEBUG 模式 → 真实调用
        client = _build_client()
        if client and not settings.DEBUG:
            return WechatPayService._real_jsapi_prepay(client, order)

        # 开发模式 → 返回模拟参数
        logger.info(f'[WechatPay] 开发模式，返回模拟 pay_params for order {order.id}')
        return {
            'pay_params': _generate_mock_pay_sign(),
            'pay_method': 'jsapi',
            'debug': True,
        }

    @staticmethod
    def _real_jsapi_prepay(client, order) -> dict:
        """真实 JSAPI 统一下单"""
        from wechatpayv3 import WeChatPayType

        result = client.pay(
            description=f'订单 {order.order_number}',
            out_trade_no=order.order_number,
            amount={
                'total': int(float(order.final_amount) * 100),  # 单位：分
                'currency': 'CNY',
            },
            payer={},  # JSAPI 需要 openid，这里先留空
            pay_type=WeChatPayType.JSAPI,
        )

        if 'code' in result:
            raise RuntimeError(f'微信统一下单失败: {result.get("message", result)}')

        prepay_id = result.get('prepay_id', '')
        # 用 prepay_id 生成前端调起参数
        pay_params = client.sign_jsapi(prepay_id)

        return {
            'pay_params': pay_params,
            'pay_method': 'jsapi',
            'prepay_id': prepay_id,
            'debug': False,
        }

    @staticmethod
    def h5_prepay(order) -> dict:
        """
        H5 支付（外部浏览器）
        :param order: Order 实例
        :return: 包含 mweb_url 的字典
        """
        client = _build_client()
        if client and not settings.DEBUG:
            return WechatPayService._real_h5_prepay(client, order)

        logger.info(f'[WechatPay] 开发模式，返回模拟 mweb_url for order {order.id}')
        return {
            'mweb_url': _generate_mock_mweb_url(order.id, float(order.final_amount)),
            'pay_method': 'h5',
            'debug': True,
        }

    @staticmethod
    def _real_h5_prepay(client, order) -> dict:
        """真实 H5 支付统一下单"""
        from wechatpayv3 import WeChatPayType

        result = client.pay(
            description=f'订单 {order.order_number}',
            out_trade_no=order.order_number,
            amount={
                'total': int(float(order.final_amount) * 100),
                'currency': 'CNY',
            },
            scene_info={
                'payer_client_ip': '127.0.0.1',
                'h5_info': {'type': 'Wap'},
            },
            pay_type=WeChatPayType.H5,
        )

        if 'code' in result:
            raise RuntimeError(f'微信 H5 支付下单失败: {result.get("message", result)}')

        return {
            'mweb_url': result.get('h5_url', ''),
            'pay_method': 'h5',
            'prepay_id': result.get('prepay_id', ''),
            'debug': False,
        }

    @staticmethod
    def verify_notify(request) -> dict:
        """
        验证微信支付回调通知
        :param request: Django request
        :return: {'out_trade_no': ..., 'transaction_id': ..., 'trade_state': ...}
        """
        client = _build_client()
        if not client:
            raise RuntimeError('微信支付配置缺失，无法验证回调')

        # 验证签名
        verified, callback_data = client.callback(
            request.headers,
            request.body,
        )

        if not verified:
            raise RuntimeError('微信支付回调签名验证失败')

        resource = callback_data.get('resource', {})
        return {
            'out_trade_no': resource.get('out_trade_no', ''),
            'transaction_id': resource.get('transaction_id', ''),
            'trade_state': resource.get('trade_state', ''),
            'total': resource.get('amount', {}).get('total', 0),
        }

    @staticmethod
    def refund(payment) -> dict:
        """
        申请退款
        :param payment: Payment 实例
        :return: 退款结果
        """
        client = _build_client()
        if not client:
            raise RuntimeError('微信支付配置缺失，无法退款')

        out_refund_no = f'REFUND_{payment.id}_{int(time.time())}'
        amount = int(float(payment.amount) * 100)

        result = client.refund(
            out_refund_no=out_refund_no,
            refund={
                'total': amount,
                'refund': amount,
                'currency': 'CNY',
            },
            transaction_id=payment.transaction_id,
        )

        if 'code' in result:
            raise RuntimeError(f'微信退款失败: {result.get("message", result)}')

        return result
