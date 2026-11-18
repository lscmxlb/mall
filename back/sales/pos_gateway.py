"""M4 补强：POS 在线收款通道（对标 C_PaymentProcessor，复用 orders 侧支付插件链路）。

- 通道对应关系：微信 → `wechat_pay` 插件，支付宝/银行卡 → `yspay`（银盛聚合）插件；
- 本模块只做上游调用（下单/查单）与返回归一化，**不落财务账**：
  查单成功后由 `sales.pos_services.settle_online_payment` 建收款单并核销应收，
  与 `orders.payment_gateway` 的「查单 → `pay_order_if_pending`」同一分层口径；
- 插件未开通/上游拒绝一律抛 `ValueError`（视图转 400），调用方处于事务内时整笔回滚，
  不会留下半状态收款行；
- 现金与其他线下方式不走本模块，收银行为仍是即时完成（`PosPayment.Status.PAID`）。
"""
from decimal import Decimal

from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status

from .models import PosPayment

# 收银台支付方式 → 支付插件编码
GATEWAY_FOR_METHOD = {
    PosPayment.Method.WECHAT: 'wechat_pay',
    PosPayment.Method.ALIPAY: 'yspay',
    PosPayment.Method.CARD: 'yspay',
}
PLUGIN_LABELS = {'wechat_pay': '微信支付', 'yspay': '银盛支付'}
# 收银台是扫码/跳转场景，走 h5 通道（不需要买家 openid）
DEFAULT_SCENE = 'h5'


def gateway_for_method(method):
    """该支付方式可用的在线通道（无则返回空串，表示线下即时收款）。"""
    return GATEWAY_FOR_METHOD.get(method, '')


def plugin_enabled(tenant, plugin_code):
    return tenant_plugin_status(tenant, plugin_code) == TenantPlugin.Status.ENABLED


def available_gateways(tenant):
    """收银台通道目录：给出支付方式、对应插件与是否已开通，供前端渲染在线按钮。"""
    rows = []
    for method, label in PosPayment.Method.choices:
        plugin = gateway_for_method(method)
        rows.append({
            'method': method,
            'label': label,
            'gateway': plugin,
            'gateway_label': PLUGIN_LABELS.get(plugin, ''),
            'online': bool(plugin),
            'enabled': bool(plugin) and plugin_enabled(tenant, plugin),
        })
    return rows


def _fen(amount):
    return int((Decimal(amount) * 100).to_integral_value())


def _normalize_query(plugin_code, result):
    """两家通道的查单字段不同，归一化成 {paid, trade_state, transaction_id, amount_fen}。"""
    if plugin_code == 'yspay':
        return {
            'trade_state': result.get('trade_status') or '',
            'transaction_id': result.get('trade_no') or '',
            'amount_fen': result.get('amount_fen'),
        }
    return {
        'trade_state': result.get('trade_state') or '',
        'transaction_id': result.get('transaction_id') or '',
        'amount_fen': (result.get('amount') or {}).get('total'),
    }


def begin_payment(payment, *, tenant, notify_url='', client_ip='', scene=DEFAULT_SCENE):
    """在线收款下单：回填通道参数，返回可唤起支付的载荷。"""
    if not payment.gateway:
        raise ValueError('该收款行不是在线支付，无需下单')
    try:
        result = invoke_plugin(tenant, payment.gateway, 'create_payment', {
            'scene': scene,
            'out_trade_no': payment.out_trade_no,
            'amount_fen': _fen(payment.amount),
            'description': f'POS {payment.order.code}',
            'notify_url': notify_url,
            'client_ip': client_ip or '127.0.0.1',
        })
    except ServicePluginError as exc:
        raise ValueError(f'{PLUGIN_LABELS.get(payment.gateway, payment.gateway)}下单失败：{exc}') from exc
    pay_params = {
        key: value for key, value in (result or {}).items()
        if key in ('pay_params', 'h5_url', 'redirect_url', 'prepay_id', 'trade_no', 'scene')
    }
    return {
        'pay_params': pay_params,
        'transaction_id': (result or {}).get('trade_no') or '',
        'debug': bool((result or {}).get('debug')),
    }


def query_payment(payment, *, tenant):
    """查单并归一化；已支付时校验金额，防止按错额落账。"""
    if not payment.gateway:
        raise ValueError('该收款行不是在线支付，无法查单')
    try:
        result = invoke_plugin(tenant, payment.gateway, 'query_order', {
            'out_trade_no': payment.out_trade_no,
            'amount_fen': _fen(payment.amount),
        })
    except ServicePluginError as exc:
        raise ValueError(f'查单失败：{exc}') from exc
    normalized = _normalize_query(payment.gateway, result or {})
    paid = normalized['trade_state'] == 'SUCCESS'
    if paid:
        amount_fen = normalized.get('amount_fen')
        if amount_fen is not None and int(amount_fen) != _fen(payment.amount):
            raise ValueError(
                '通道金额与收款金额不一致（'
                f'通道 {amount_fen} 分 / 收款 {_fen(payment.amount)} 分），已拒绝落账'
            )
    return {
        'paid': paid,
        'trade_state': normalized['trade_state'],
        'transaction_id': normalized['transaction_id'],
        'debug': bool((result or {}).get('debug')),
    }
