"""微信支付插件适配器（PLG-2）：服务商子商户模式。

- invoke：create_payment（JSAPI/H5 下单）、query_order（查单）、refund（退款）；
- callback：微信支付异步通知（TRANSACTION.SUCCESS 幂等落账、REFUND.* 留痕）；
- 调试规则：DEBUG/TESTING 下全链路确定性 mock（不发起真实网络请求），
  生产（DEBUG=False）一律真实调用微信 API。
"""
import json

from .. import wechatpay
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin
from ..services import platform_config

MOCK_PREPAY_PREFIX = 'mock_prepay_'
MOCK_TXN_PREFIX = 'mock_wxtxn_'
MOCK_REFUND_PREFIX = 'mock_refund_'


@register_plugin
class WechatPayAdapter(PluginAdapter):
    code = 'wechat_pay'

    # ------------------------------------------------------------------
    # invoke 分发
    # ------------------------------------------------------------------

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'create_payment':
            return self._create_payment(tenant_plugin, payload, config)
        if action == 'query_order':
            return self._query_order(tenant_plugin, payload, config)
        if action == 'refund':
            return self._refund(tenant_plugin, payload, config)
        raise ServicePluginError(f'微信支付插件不支持操作：{action}')

    # ------------------------------------------------------------------
    # 主动调用
    # ------------------------------------------------------------------

    def _sub_appid(self, tenant_plugin, config):
        appid = (config.get('sub_appid') or '').strip()
        if appid:
            return appid
        return (tenant_plugin.tenant.wx_appid or '').strip()

    def _partner_core(self, tenant_plugin):
        plugin = tenant_plugin.plugin
        cfg = platform_config(plugin)
        return cfg, wechatpay.get_partner_core(
            mch_id=cfg['mch_id'],
            cert_serial_no=cfg['cert_serial_no'],
            private_key=cfg['private_key'],
            apiv3_key=cfg['api_v3_key'],
        )

    def _create_payment(self, tenant_plugin, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        amount_fen = int(payload.get('amount_fen') or 0)
        scene = (payload.get('scene') or 'mp').lower()
        if not out_trade_no or amount_fen <= 0:
            raise ServicePluginError('下单参数不完整（out_trade_no / amount_fen）')
        sub_appid = self._sub_appid(tenant_plugin, config)

        if debug_fallback_enabled():
            return self._mock_create_payment(out_trade_no, scene, sub_appid)

        if scene == 'mp' and not sub_appid:
            raise ServicePluginError('未配置小程序 AppID（租户 wx_appid 或插件 sub_appid）')
        cfg, core = self._partner_core(tenant_plugin)
        common = dict(
            sp_mchid=cfg['mch_id'],
            sub_mchid=(config.get('sub_mch_id') or '').strip(),
            sub_appid=sub_appid,
            out_trade_no=out_trade_no,
            amount_fen=amount_fen,
            description=(payload.get('description') or f'订单 {out_trade_no}')[:127],
            notify_url=payload.get('notify_url') or '',
        )
        if scene == 'h5':
            h5_url = wechatpay.partner_h5_prepay(
                core, client_ip=payload.get('client_ip') or '127.0.0.1', **common,
            )
            return {'scene': 'h5', 'h5_url': h5_url, 'out_trade_no': out_trade_no, 'debug': False}

        openid = (payload.get('openid') or '').strip()
        if not openid:
            raise ServicePluginError('用户未绑定微信（缺少 openid），无法发起小程序支付')
        prepay_id = wechatpay.partner_jsapi_prepay(core, openid=openid, **common)
        pay_params = wechatpay.jsapi_pay_params(core, sub_appid, prepay_id)
        return {
            'scene': 'mp', 'prepay_id': prepay_id, 'pay_params': pay_params,
            'out_trade_no': out_trade_no, 'debug': False,
        }

    def _mock_create_payment(self, out_trade_no, scene, sub_appid):
        prepay_id = f'{MOCK_PREPAY_PREFIX}{out_trade_no}'
        if scene == 'h5':
            return {
                'scene': 'h5',
                'h5_url': f'https://mock.wxpay.local/h5/{out_trade_no}',
                'out_trade_no': out_trade_no,
                'debug': True,
            }
        return {
            'scene': 'mp',
            'prepay_id': prepay_id,
            'pay_params': {
                'appId': sub_appid or 'wx_mock_sub_appid',
                'timeStamp': '0',
                'nonceStr': 'mock_nonce_str',
                'package': f'prepay_id={prepay_id}',
                'signType': 'RSA',
                'paySign': 'mock_pay_sign',
            },
            'out_trade_no': out_trade_no,
            'debug': True,
        }

    def _query_order(self, tenant_plugin, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        if not out_trade_no:
            raise ServicePluginError('查单参数不完整（out_trade_no）')
        if debug_fallback_enabled():
            return {
                'out_trade_no': out_trade_no,
                'trade_state': 'SUCCESS',
                'transaction_id': f'{MOCK_TXN_PREFIX}{out_trade_no}',
                'amount': {'total': int(payload.get('amount_fen') or 0), 'currency': 'CNY'},
                'debug': True,
            }
        cfg, core = self._partner_core(tenant_plugin)
        result = wechatpay.partner_query_order(
            core,
            sp_mchid=cfg['mch_id'],
            sub_mchid=(config.get('sub_mch_id') or '').strip(),
            out_trade_no=out_trade_no,
        )
        result['debug'] = False
        return result

    def _refund(self, tenant_plugin, payload, config):
        out_trade_no = payload.get('out_trade_no') or ''
        out_refund_no = payload.get('out_refund_no') or ''
        if not out_trade_no or not out_refund_no:
            raise ServicePluginError('退款参数不完整（out_trade_no / out_refund_no）')
        if debug_fallback_enabled():
            return {
                'refund_id': f'{MOCK_REFUND_PREFIX}{out_refund_no}',
                'out_refund_no': out_refund_no,
                'status': 'PROCESSING',
                'debug': True,
            }
        cfg, core = self._partner_core(tenant_plugin)
        result = wechatpay.partner_refund(
            core,
            sub_mchid=(config.get('sub_mch_id') or '').strip(),
            out_trade_no=out_trade_no,
            out_refund_no=out_refund_no,
            amount_fen=int(payload.get('amount_fen') or 0),
            refund_fen=int(payload.get('refund_fen') or 0),
            reason=payload.get('reason') or '',
            notify_url=payload.get('notify_url') or '',
        )
        result['debug'] = False
        return result

    # ------------------------------------------------------------------
    # 回调
    # ------------------------------------------------------------------

    def callback(self, tenant_plugin, request):
        payload = self._callback_payload(tenant_plugin, request)
        event_type = payload.get('event_type') or ''
        resource = payload.get('resource') or {}
        if event_type == 'TRANSACTION.SUCCESS':
            return self._handle_payment_success(resource)
        if event_type.startswith('REFUND.'):
            return {
                'handle': 'refund',
                'event_type': event_type,
                'out_refund_no': resource.get('out_refund_no', ''),
                'refund_status': resource.get('refund_status', ''),
            }
        return {'handle': 'ignored', 'event_type': event_type}

    def _callback_payload(self, tenant_plugin, request):
        if debug_fallback_enabled():
            try:
                data = json.loads(request.body.decode('utf-8') or '{}')
            except ValueError as exc:
                raise ServicePluginError('回调载荷解析失败') from exc
            if data.get('dev') is not True:
                raise ServicePluginError('调试模式仅接受 dev 回调载荷（微信签名回调需生产环境）')
            resource = data.get('resource') or {
                'out_trade_no': data.get('out_trade_no', ''),
                'out_refund_no': data.get('out_refund_no', ''),
                'transaction_id': data.get('transaction_id', ''),
                'trade_state': data.get('trade_state', 'SUCCESS'),
                'amount': data.get('amount') or {'total': data.get('amount_fen')},
            }
            return {
                'event_type': data.get('event_type', 'TRANSACTION.SUCCESS'),
                'resource': resource,
            }
        cfg, core = self._partner_core(tenant_plugin)
        data = wechatpay.verify_callback(core, request.headers, request.body)
        if not data:
            raise ServicePluginError('微信支付回调验签或解密失败')
        return data

    def _handle_payment_success(self, resource):
        from orders.models import Order
        from orders.services import pay_order_if_pending

        out_trade_no = resource.get('out_trade_no') or ''
        if not out_trade_no:
            raise ServicePluginError('回调缺少 out_trade_no')
        trade_state = resource.get('trade_state') or 'SUCCESS'
        order = Order.objects.filter(order_number=out_trade_no).first()
        if order is None:
            raise ServicePluginError(f'订单不存在：{out_trade_no}')
        if trade_state != 'SUCCESS':
            return {
                'handle': 'payment', 'out_trade_no': out_trade_no,
                'trade_state': trade_state, 'settled': False,
            }
        total = (resource.get('amount') or {}).get('total')
        order_fen = int(order.final_amount * 100)
        if total is not None and int(total) != order_fen:
            raise ServicePluginError(f'回调金额不一致：微信 {total} 分 / 订单 {order_fen} 分')
        payment = pay_order_if_pending(
            order.id,
            payment_method='wechat',
            transaction_id=resource.get('transaction_id') or '',
            remark='微信支付回调',
        )
        return {
            'handle': 'payment', 'out_trade_no': out_trade_no, 'trade_state': trade_state,
            'order_id': order.id, 'settled': payment is not None,
        }
