"""旧微信支付调试通道。

真实支付统一走 service_plugins 微信支付插件；本模块仅在 DEBUG 下返回模拟参数，
用于本地联调旧确认式支付流程，不再读取 batch.Config 中的支付配置。
"""
import logging
import random
import string
import time

from django.conf import settings

logger = logging.getLogger(__name__)


def _generate_mock_pay_sign() -> dict:
    now = str(int(time.time()))
    nonce = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
    return {
        'appId': 'wx_mock_appid',
        'timeStamp': now,
        'nonceStr': nonce,
        'package': 'prepay_id=wx_mock_prepay_' + ''.join(random.choices(string.digits, k=24)),
        'signType': 'RSA',
        'paySign': 'mock_sign_' + ''.join(random.choices(string.ascii_letters + string.digits, k=16)),
    }


class WechatPayService:
    """未开通真实网关时的确定性模拟支付服务（开关见 settings.MOCK_EXTERNAL_SERVICES）。"""

    @staticmethod
    def _ensure_mock_available():
        if not getattr(settings, 'MOCK_EXTERNAL_SERVICES', settings.DEBUG):
            raise RuntimeError('该店铺未开通微信支付')

    @staticmethod
    def jsapi_prepay(order) -> dict:
        WechatPayService._ensure_mock_available()
        logger.info('[WechatPay] 调试模式，返回模拟 pay_params for order %s', order.id)
        return {
            'pay_params': _generate_mock_pay_sign(),
            'pay_method': 'jsapi',
            'debug': True,
        }

    @staticmethod
    def h5_prepay(order) -> dict:
        WechatPayService._ensure_mock_available()
        logger.info('[WechatPay] 调试模式，返回模拟 mweb_url for order %s', order.id)
        return {
            'mweb_url': f'/h5/orders/{order.id}/pay-confirm?amount={order.final_amount}',
            'pay_method': 'h5',
            'debug': True,
        }
