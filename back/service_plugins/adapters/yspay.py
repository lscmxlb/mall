"""银盛支付插件适配器（PLG-5）：第二支付通道（租户自有模式）。

- invoke：create_payment（jsapi/h5 统一下单）、query_order（查单）、refund（退款）；
- callback：支付成功（金额比对防篡改 + 幂等落账）、REFUND.* 事件留痕；
- 调试规则：DEBUG/TESTING 下全链确定性 mock（不发起真实网络请求），
  生产（DEBUG=False）一律真实调用银盛网关（settings.YSPAY_GATEWAY 可覆盖）。
"""
import json

from .. import yspay
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin
from ..services import tenant_config

MOCK_TRADE_PREFIX = 'mock_yspay_'
MOCK_REFUND_PREFIX = 'mock_refund_YS'
MOCK_H5_PREFIX = 'https://mock.yspay.local/pay/'


@register_plugin
class YspayAdapter(PluginAdapter):
    code = 'yspay'

    # ------------------------------------------------------------------
    # invoke 分发
    # ------------------------------------------------------------------

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'create_payment':
            return self._create_payment(payload, config)
        if action == 'query_order':
            return self._query_order(payload, config)
        if action == 'refund':
            return self._refund(payload, config)
        raise ServicePluginError(f'银盛支付插件不支持操作：{action}')

    def _credentials(self, config):
        return (config.get('merchant_no') or '').strip(), (config.get('secret') or '').strip()

    # ------------------------------------------------------------------
    # 主动调用
    # ------------------------------------------------------------------

    def _create_payment(self, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        amount_fen = int(payload.get('amount_fen') or 0)
        scene = (payload.get('scene') or 'mp').lower()
        if not out_trade_no or amount_fen <= 0:
            raise ServicePluginError('下单参数不完整（out_trade_no / amount_fen）')

        if debug_fallback_enabled():
            return self._mock_create_payment(out_trade_no, scene)

        merchant_no, secret = self._credentials(config)
        trade_type = 'h5' if scene == 'h5' else 'jsapi'
        if trade_type == 'jsapi' and not (payload.get('openid') or '').strip():
            raise ServicePluginError('用户未绑定微信（缺少 openid），无法发起银盛 JSAPI 支付')
        data = yspay.unified_order(
            merchant_no=merchant_no,
            secret=secret,
            out_trade_no=out_trade_no,
            amount_fen=amount_fen,
            trade_type=trade_type,
            notify_url=payload.get('notify_url') or '',
            subject=payload.get('description') or f'订单 {out_trade_no}',
            openid=(payload.get('openid') or '').strip(),
            client_ip=payload.get('client_ip') or '127.0.0.1',
        )
        result = {
            'out_trade_no': out_trade_no,
            'trade_no': data.get('trade_no') or '',
            'debug': False,
        }
        if trade_type == 'h5':
            result['scene'] = 'h5'
            result['redirect_url'] = data.get('redirect_url') or ''
        else:
            result['scene'] = 'mp'
            result['pay_params'] = data.get('pay_params') or {}
        return result

    def _mock_create_payment(self, out_trade_no, scene):
        trade_no = f'{MOCK_TRADE_PREFIX}{out_trade_no}'
        if scene == 'h5':
            return {
                'scene': 'h5',
                'redirect_url': f'{MOCK_H5_PREFIX}{out_trade_no}',
                'out_trade_no': out_trade_no,
                'trade_no': trade_no,
                'debug': True,
            }
        return {
            'scene': 'mp',
            'trade_no': trade_no,
            'pay_params': {
                'appId': 'wx_mock_yspay_appid',
                'timeStamp': '0',
                'nonceStr': 'mock_nonce_str',
                'package': f'prepay_id={trade_no}',
                'signType': 'MD5',
                'paySign': 'mock_ys_pay_sign',
            },
            'out_trade_no': out_trade_no,
            'debug': True,
        }

    def _query_order(self, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        if not out_trade_no:
            raise ServicePluginError('查单参数不完整（out_trade_no）')
        if debug_fallback_enabled():
            return {
                'out_trade_no': out_trade_no,
                'trade_status': 'SUCCESS',
                'trade_no': f'{MOCK_TRADE_PREFIX}{out_trade_no}',
                'amount_fen': int(payload.get('amount_fen') or 0),
                'debug': True,
            }
        merchant_no, secret = self._credentials(config)
        data = yspay.query_order(merchant_no=merchant_no, secret=secret, out_trade_no=out_trade_no)
        return {
            'out_trade_no': out_trade_no,
            'trade_status': data.get('trade_status') or '',
            'trade_no': data.get('trade_no') or '',
            'amount_fen': int(data.get('amount') or 0),
            'debug': False,
        }

    def _refund(self, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        out_refund_no = payload.get('out_refund_no') or ''
        if not out_trade_no or not out_refund_no:
            raise ServicePluginError('退款参数不完整（out_trade_no / out_refund_no）')
        if debug_fallback_enabled():
            return {
                'refund_no': f'{MOCK_REFUND_PREFIX}{out_refund_no}',
                'out_refund_no': out_refund_no,
                'status': 'SUCCESS',
                'debug': True,
            }
        merchant_no, secret = self._credentials(config)
        data = yspay.refund(
            merchant_no=merchant_no,
            secret=secret,
            out_trade_no=out_trade_no,
            out_refund_no=out_refund_no,
            refund_fen=int(payload.get('refund_fen') or 0),
            reason=payload.get('reason') or '',
        )
        return {
            'refund_no': data.get('refund_no') or '',
            'out_refund_no': out_refund_no,
            'status': data.get('status') or '',
            'debug': False,
        }

    # ------------------------------------------------------------------
    # 回调
    # ------------------------------------------------------------------

    def callback(self, tenant_plugin, request):
        payload = self._callback_payload(tenant_plugin, request)
        event_type = payload.get('event_type') or ''
        if event_type == 'PAY_SUCCESS':
            return self._handle_payment_success(payload)
        if event_type.startswith('REFUND.'):
            return {
                'handle': 'refund',
                'event_type': event_type,
                'out_refund_no': payload.get('out_refund_no', ''),
                'refund_status': payload.get('refund_status', ''),
            }
        return {'handle': 'ignored', 'event_type': event_type}

    def _callback_payload(self, tenant_plugin, request):
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except ValueError as exc:
            raise ServicePluginError('回调载荷解析失败') from exc
        if debug_fallback_enabled():
            if data.get('dev') is not True:
                raise ServicePluginError('调试模式仅接受 dev 回调载荷（银盛验签回调需生产环境）')
            return data
        config = tenant_config(tenant_plugin)
        secret = (config.get('secret') or '').strip()
        if not secret:
            raise ServicePluginError('未配置银盛支付商户密钥（secret）')
        if not yspay.verify_sign(data, secret):
            raise ServicePluginError('银盛支付回调验签失败')
        return data

    def _handle_payment_success(self, payload):
        from orders.models import Order
        from orders.services import pay_order_if_pending

        out_trade_no = payload.get('out_trade_no') or ''
        if not out_trade_no:
            raise ServicePluginError('回调缺少 out_trade_no')
        order = Order.objects.filter(order_number=out_trade_no).first()
        if order is None:
            raise ServicePluginError(f'订单不存在：{out_trade_no}')
        total = payload.get('amount_fen')
        if total is None:
            total = payload.get('amount')
        order_fen = int(order.final_amount * 100)
        if total is not None and int(total) != order_fen:
            raise ServicePluginError(f'回调金额不一致：银盛 {total} 分 / 订单 {order_fen} 分')
        payment = pay_order_if_pending(
            order.id,
            payment_method='yspay',
            transaction_id=payload.get('trade_no') or '',
            remark='银盛支付回调',
        )
        return {
            'handle': 'payment', 'out_trade_no': out_trade_no,
            'order_id': order.id, 'settled': payment is not None,
        }
