"""订单侧与微信支付插件（service_plugins）的桥接层（PLG-2）。

- 插件启用（TenantPlugin.status == enabled）时，支付下单/查单/退款走插件通道（服务商子商户）；
- 未启用时返回 None，调用方仅在 DEBUG/TESTING 回退旧确认式模拟（orders/wechat_pay.py），生产未开通插件返回 400；
- request.tenant 由 TenantRoutingMiddleware 注入；无租户上下文（如单元测试）视为未启用。
"""
from decimal import Decimal

from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status

PLUGIN_CODE = 'wechat_pay'


def plugin_enabled(tenant):
    return tenant_plugin_status(tenant, PLUGIN_CODE) == TenantPlugin.Status.ENABLED


def _fen(amount):
    return int((Decimal(amount) * 100).to_integral_value())


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '') or '127.0.0.1'


def _openid_for(order):
    from authentication.models import WechatBinding

    if not order.user_id:
        return ''
    binding = (
        WechatBinding.objects.filter(user_id=order.user_id)
        .order_by('-last_login_at', '-id')
        .first()
    )
    return binding.openid if binding else ''


def create_wechat_payment(order, request, scene='mp'):
    """微信支付下单（插件通道）。返回 {pay_params|h5_url, debug, ...}；未启用返回 None。"""
    tenant = getattr(request, 'tenant', None)
    if not plugin_enabled(tenant):
        return None
    return invoke_plugin(tenant, PLUGIN_CODE, 'create_payment', {
        'scene': scene,
        'order_id': order.id,
        'out_trade_no': order.order_number,
        'amount_fen': _fen(order.final_amount),
        'description': f'订单 {order.order_number}',
        'notify_url': request.build_absolute_uri(f'/api/service-plugins/callback/{PLUGIN_CODE}/'),
        'client_ip': _client_ip(request),
        'openid': _openid_for(order),
    })


def sync_wechat_payment(order, request):
    """查单并幂等落账。返回 {paid, trade_state, debug, settled}；未启用返回 None。"""
    tenant = getattr(request, 'tenant', None)
    if not plugin_enabled(tenant):
        return None
    result = invoke_plugin(tenant, PLUGIN_CODE, 'query_order', {
        'out_trade_no': order.order_number,
        'amount_fen': _fen(order.final_amount),
    })
    trade_state = result.get('trade_state', '')
    paid = trade_state == 'SUCCESS'
    settled = False
    if paid:
        total = (result.get('amount') or {}).get('total')
        if total is not None and int(total) != _fen(order.final_amount):
            raise ServicePluginError('微信支付金额与订单金额不一致，已拒绝落账')
        from orders.services import pay_order_if_pending
        payment = pay_order_if_pending(
            order.id,
            payment_method='wechat',
            transaction_id=result.get('transaction_id', ''),
            remark='微信支付查单落账',
        )
        settled = payment is not None
    return {
        'paid': paid,
        'trade_state': trade_state,
        'debug': bool(result.get('debug')),
        'settled': settled,
    }


def refund_wechat_payment(order, request, reason=''):
    """插件退款（全额，幂等单号 RF<订单号>）。未启用或非插件交易返回 None（跳过）。"""
    tenant = getattr(request, 'tenant', None)
    if not plugin_enabled(tenant):
        return None
    payment = (
        order.payments.filter(payment_method='wechat', status='success')
        .order_by('-id')
        .first()
    )
    if payment is None:
        return None
    if (payment.transaction_id or '').startswith('WX'):
        return None  # 旧确认式通道交易号（无真实微信单），无法走微信退款
    amount_fen = _fen(payment.amount)
    return invoke_plugin(tenant, PLUGIN_CODE, 'refund', {
        'out_trade_no': order.order_number,
        'out_refund_no': f'RF{order.order_number}',
        'amount_fen': amount_fen,
        'refund_fen': amount_fen,
        'reason': reason or f'订单 {order.order_number} 退款',
    })


# ---------------------------------------------------------------------------
# 银盛支付（PLG-5，第二支付通道；无旧确认式通道）
# ---------------------------------------------------------------------------

YSPAY_PLUGIN_CODE = 'yspay'


def yspay_plugin_enabled(tenant):
    return tenant_plugin_status(tenant, YSPAY_PLUGIN_CODE) == TenantPlugin.Status.ENABLED


def create_yspay_payment(order, request, scene='mp'):
    """银盛支付下单（插件通道）。返回 {pay_params|redirect_url, debug, ...}；未启用返回 None。"""
    tenant = getattr(request, 'tenant', None)
    if not yspay_plugin_enabled(tenant):
        return None
    return invoke_plugin(tenant, YSPAY_PLUGIN_CODE, 'create_payment', {
        'scene': scene,
        'order_id': order.id,
        'out_trade_no': order.order_number,
        'amount_fen': _fen(order.final_amount),
        'description': f'订单 {order.order_number}',
        'notify_url': request.build_absolute_uri(f'/api/service-plugins/callback/{YSPAY_PLUGIN_CODE}/'),
        'client_ip': _client_ip(request),
        'openid': _openid_for(order),
    })


def sync_yspay_payment(order, request):
    """银盛查单并幂等落账。返回 {paid, trade_state, trade_no, debug, settled}；未启用返回 None。"""
    tenant = getattr(request, 'tenant', None)
    if not yspay_plugin_enabled(tenant):
        return None
    result = invoke_plugin(tenant, YSPAY_PLUGIN_CODE, 'query_order', {
        'out_trade_no': order.order_number,
        'amount_fen': _fen(order.final_amount),
    })
    trade_state = result.get('trade_status', '')
    paid = trade_state == 'SUCCESS'
    settled = False
    if paid:
        total = result.get('amount_fen')
        if total is not None and int(total) != _fen(order.final_amount):
            raise ServicePluginError('银盛支付金额与订单金额不一致，已拒绝落账')
        from orders.services import pay_order_if_pending
        payment = pay_order_if_pending(
            order.id,
            payment_method='yspay',
            transaction_id=result.get('trade_no', ''),
            remark='银盛支付查单落账',
        )
        settled = payment is not None
    return {
        'paid': paid,
        'trade_state': trade_state,
        'trade_no': result.get('trade_no', ''),
        'debug': bool(result.get('debug')),
        'settled': settled,
    }


def refund_yspay_payment(order, request, reason=''):
    """银盛插件退款（全额，幂等单号 YS<订单号>）。未启用或非插件交易返回 None（跳过）。"""
    tenant = getattr(request, 'tenant', None)
    if not yspay_plugin_enabled(tenant):
        return None
    payment = (
        order.payments.filter(payment_method='yspay', status='success')
        .order_by('-id')
        .first()
    )
    if payment is None:
        return None
    if (payment.transaction_id or '').startswith('TXN'):
        return None  # 确认式通道生成的交易号（无真实银盛单），无法走银盛退款
    amount_fen = _fen(payment.amount)
    return invoke_plugin(tenant, YSPAY_PLUGIN_CODE, 'refund', {
        'out_trade_no': order.order_number,
        'out_refund_no': f'YS{order.order_number}',
        'amount_fen': amount_fen,
        'refund_fen': amount_fen,
        'reason': reason or f'订单 {order.order_number} 退款',
    })


def available_channels(tenant):
    """商城可用支付通道：微信支付为既有通道恒定可用；银盛按插件开通状态实时判定。"""
    return [
        {'code': 'wechat', 'name': '微信支付', 'enabled': True},
        {'code': 'yspay', 'name': '银盛支付', 'enabled': yspay_plugin_enabled(tenant)},
    ]
