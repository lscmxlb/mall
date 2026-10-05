"""订单核心服务层：状态机 + 库存集成（D17）

库存语义：下单锁定（sale_lock）→ 支付出库（sale_out）→ 取消释放（sale_unlock）→ 售后退货回库（refund_in）。
所有库存变更经 warehouse.services.record_movement 单一写入口落流水。
"""
import logging

from django.db import transaction
from django.utils import timezone

from core.services import next_number
from warehouse.models import Warehouse
from warehouse.services import record_movement
from .models import Channel, MallOrder, Order, OrderItem, OrderLog, OrderStatusHistory, Payment

logger = logging.getLogger(__name__)

STATUS_TRANSITIONS = {
    'pending': {'confirmed', 'cancelled'},
    'confirmed': {'shipped', 'delivered', 'refunded'},
    'shipped': {'delivered'},
    'delivered': {'refunded'},
}


def _default_warehouse():
    return Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()


def product_image_url(product):
    img = product.featured_image
    if img and img.file:
        try:
            return img.file.url
        except ValueError:
            return ''
    return ''


def _log(order, action, description, operator=None):
    OrderLog.objects.create(order=order, user=operator, action=action, description=description)


def transition_order(order, to_status, operator=None, reason=''):
    """通用状态流转：校验合法性 + 落日志与状态历史。"""
    valid_next = STATUS_TRANSITIONS.get(order.status, set())
    if to_status not in valid_next:
        raise ValueError(f'不允许从 {order.status} 流转到 {to_status}')

    from_status = order.status
    order.status = to_status
    order.save(update_fields=['status', 'updated_at'])
    _log(order, f'{from_status}_to_{to_status}',
         f'订单状态从 {from_status} 变更为 {to_status}', operator)
    OrderStatusHistory.objects.create(
        order=order, from_status=from_status, to_status=to_status,
        operator=operator, reason=reason,
    )
    return order


def create_order(*, user, validated_items, channel_code='mall', receiver=None,
                 payment_method='', order_type='product', notes='',
                 coupon_user_id=None, extra_fields=None):
    """创建订单：取号 → 计价 → 落单（渠道扩展）→ 库存锁定（sale_lock）。

    validated_items: [{product, sku, quantity}]（由序列化层校验商品状态/可用库存后传入）
    receiver: 商城渠道收货信息 dict（name/phone/province/city/district/detail/postal_code）
    """
    from decimal import Decimal

    channel = Channel.objects.filter(code=channel_code, is_active=True).first()
    if channel is None:
        raise ValueError(f'渠道 {channel_code} 不存在或未启用')
    if channel_code == 'mall' and not receiver:
        raise ValueError('商城渠道下单必须提供收货信息')

    order_number = next_number('sale_order')

    total_amount = Decimal('0')
    item_snapshots = []
    for item in validated_items:
        sku = item['sku']
        quantity = item['quantity']
        unit_price = sku.price
        item_total = unit_price * quantity
        total_amount += item_total
        item_snapshots.append({
            'product': item['product'],
            'sku': sku,
            'quantity': quantity,
            'unit_price': unit_price,
            'total_price': item_total,
        })

    discount_amount = Decimal('0')
    if coupon_user_id:
        try:
            from coupon.models import CouponUser
            cu = CouponUser.objects.get(id=coupon_user_id, user=user, status='unused')
            coupon = cu.coupon
            if not (coupon.min_order_amount > 0 and total_amount < coupon.min_order_amount):
                if coupon.type == 'discount':
                    discount_amount = Decimal(str(coupon.value))
                elif coupon.type == 'percentage':
                    discount_amount = total_amount * Decimal(str(coupon.value))
                    if coupon.max_discount and discount_amount > coupon.max_discount:
                        discount_amount = coupon.max_discount
                discount_amount = discount_amount.quantize(Decimal('0.01'))
        except Exception:
            logger.warning('优惠券 %s 校验失败，忽略', coupon_user_id, exc_info=True)

    final_amount = total_amount - discount_amount

    merchant = None
    if item_snapshots:
        merchant = item_snapshots[0]['product'].merchant

    extra_fields = extra_fields or {}

    with transaction.atomic():
        order = Order.objects.create(
            user=user,
            channel=channel,
            merchant=merchant,
            order_number=order_number,
            total_amount=total_amount,
            discount_amount=discount_amount,
            final_amount=final_amount,
            payment_method=payment_method,
            order_type=order_type,
            notes=notes,
            **extra_fields,
        )

        if channel_code == 'mall':
            MallOrder.objects.create(
                order=order,
                receiver_name=receiver.get('name', ''),
                receiver_phone=receiver.get('phone', ''),
                province=receiver.get('province', ''),
                city=receiver.get('city', ''),
                district=receiver.get('district', ''),
                detail=receiver.get('detail', ''),
                postal_code=receiver.get('postal_code', ''),
                billing_address=receiver.get('billing_address', '') or receiver.get('detail', ''),
            )

        warehouse = _default_warehouse()
        for snap in item_snapshots:
            sku = snap['sku']
            product = snap['product']
            specs = [
                {'type': v.spec_type.name, 'value': v.name}
                for v in sku.specs.select_related('spec_type').all()
            ]
            OrderItem.objects.create(
                order=order,
                product=product,
                sku=sku,
                sku_code=sku.code,
                specs_snapshot=specs,
                product_name=product.title,
                product_image=product_image_url(product),
                quantity=snap['quantity'],
                unit_price=snap['unit_price'],
                total_price=snap['total_price'],
            )
            if warehouse:
                record_movement(
                    sku=sku, warehouse=warehouse, biz_type='sale_lock',
                    locked_quantity=snap['quantity'],
                    biz_ref=order_number, operator=user,
                    remark=f'订单 {order_number} 下单锁定',
                )

        _log(order, 'created', f'订单创建（{channel.name}），锁定库存待支付', user)
        OrderStatusHistory.objects.create(
            order=order, from_status='', to_status='pending', operator=user,
            reason=f'{channel.name}下单',
        )

    if merchant:
        merchant.order_count = Order.objects.filter(merchant=merchant).count()
        merchant.save(update_fields=['order_count'])

    return order


def pay_order(order, *, payment_method=None, operator=None, transaction_id='', remark=''):
    """支付成功：pending → confirmed，库存锁定转为销售出库（sale_out）。"""
    if order.status != 'pending':
        raise ValueError(f'订单状态 {order.status} 不允许支付')

    payment_method = payment_method or order.payment_method or 'alipay'

    with transaction.atomic():
        payment = Payment.objects.create(
            order=order,
            amount=order.final_amount,
            payment_method=payment_method,
            status='success',
            transaction_id=transaction_id or f'TXN{order.order_number}',
            paid_at=timezone.now(),
        )

        warehouse = _default_warehouse()
        for item in order.items.select_related('sku').all():
            if warehouse:
                record_movement(
                    sku=item.sku, warehouse=warehouse, biz_type='sale_out',
                    quantity=-item.quantity, locked_quantity=-item.quantity,
                    biz_ref=order.order_number, unit_cost=item.sku.cost,
                    operator=operator, remark=f'订单 {order.order_number} 支付出库',
                )

        transition_order(order, 'confirmed', operator=operator, reason=remark or '支付成功')

    return payment


def pay_order_if_pending(order_id, *, payment_method=None, operator=None, transaction_id='', remark=''):
    """幂等落账：仅 pending 时执行支付，已处理返回 None（防回调/查单并发双落账）。"""
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(id=order_id).first()
        if order is None:
            raise ValueError(f'订单不存在：{order_id}')
        if order.status != 'pending':
            return None
        return pay_order(
            order, payment_method=payment_method, operator=operator,
            transaction_id=transaction_id, remark=remark,
        )


def cancel_order(order, *, operator=None, reason=''):
    """取消订单（仅待支付）：释放锁定库存（sale_unlock）。"""
    if order.status != 'pending':
        raise ValueError('只有待处理订单可以取消')

    with transaction.atomic():
        warehouse = _default_warehouse()
        for item in order.items.select_related('sku').all():
            if warehouse:
                record_movement(
                    sku=item.sku, warehouse=warehouse, biz_type='sale_unlock',
                    locked_quantity=-item.quantity,
                    biz_ref=order.order_number, operator=operator,
                    remark=f'订单 {order.order_number} 取消释放',
                )
        transition_order(order, 'cancelled', operator=operator, reason=reason or '取消订单')

    if order.merchant_id:
        from merchants.models import Merchant
        from django.db.models import F
        Merchant.objects.filter(id=order.merchant_id).update(order_count=F('order_count') - 1)
        Merchant.objects.filter(id=order.merchant_id, order_count__lt=0).update(order_count=0)

    return order


def ship_order(order, *, operator=None, remark=''):
    """发货：confirmed → shipped。"""
    return transition_order(order, 'shipped', operator=operator, reason=remark or '发货')


def complete_order(order, *, operator=None, remark=''):
    """完成：confirmed/shipped → delivered。"""
    return transition_order(order, 'delivered', operator=operator, reason=remark or '订单完成')


def refund_order(order, *, operator=None, reason=''):
    """退款完成：confirmed/shipped/delivered → refunded。"""
    if order.status not in ('confirmed', 'shipped', 'delivered'):
        raise ValueError(f'订单状态 {order.status} 不允许退款')
    return transition_order(order, 'refunded', operator=operator, reason=reason or '退款完成')


def return_order_stock(order, *, operator=None, reason=''):
    """售后退货回库：按订单项写 refund_in 流水（仅退货退款场景调用）。"""
    warehouse = _default_warehouse()
    movements = []
    with transaction.atomic():
        for item in order.items.select_related('sku').all():
            if warehouse:
                movements.append(record_movement(
                    sku=item.sku, warehouse=warehouse, biz_type='refund_in',
                    quantity=item.quantity,
                    biz_ref=order.order_number, unit_cost=item.sku.cost,
                    operator=operator, remark=f'订单 {order.order_number} 售后退货回库',
                ))
    return movements
