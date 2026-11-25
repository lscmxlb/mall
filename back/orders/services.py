"""订单核心服务层：状态机 + 库存集成（D17）

库存语义：下单锁定（sale_lock）→ 支付出库（sale_out）→ 取消释放（sale_unlock）→ 售后退货回库（refund_in）。
所有库存变更经 warehouse.services.record_movement 单一写入口落流水。
拆单语义（P4-3，D8）：购物车含多商家（含自营）商品时自动拆分为 主单 + 子单——
主单为支付/聚合容器（不持商品），子单按商家持商品并承担履约与库存流水。
"""
import logging
import secrets
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs
from warehouse.models import Warehouse
from warehouse.services import record_movement
from .models import (
    Channel, MallOrder, Order, OrderItem, OrderLog, OrderStatusHistory, Payment, StoreOrder,
)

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
    return img.url if img else ''


def _log(order, action, description, operator=None):
    OrderLog.objects.create(order=order, user=operator, action=action, description=description)


def fulfillment_orders(order):
    """订单的履约单元集合：拆单主单返回其子单，否则返回自身。"""
    subs = list(order.sub_orders.all())
    return subs if subs else [order]


def _merchant_of_product(product):
    """归属单一来源：listing.merchant（P4-2）。"""
    listing = getattr(product, 'mall_listing', None)
    return listing.merchant if listing else None


def _group_items_by_merchant(item_snapshots):
    """按商品归属入驻商分组（None=自营，保持首现顺序）。"""
    groups = {}
    for snap in item_snapshots:
        merchant = _merchant_of_product(snap['product'])
        key = merchant.pk if merchant else None
        group = groups.setdefault(key, {'merchant': merchant, 'items': []})
        group['items'].append(snap)
    return groups


def _group_subtotal(group):
    return sum((s['total_price'] for s in group['items']), Decimal('0'))


def _allocate_discount(groups, total_amount, discount_amount):
    """折扣按各组小计比例分摊，末组吸收舍入尾差；保证分摊之和恒等于折扣总额。"""
    keys = list(groups)
    if not keys or discount_amount <= 0:
        return {key: Decimal('0') for key in keys}
    if len(keys) == 1:
        return {keys[0]: discount_amount}
    allocations = {}
    allocated = Decimal('0')
    for key in keys[:-1]:
        share = (discount_amount * _group_subtotal(groups[key]) / total_amount).quantize(Decimal('0.01'))
        allocations[key] = share
        allocated += share
    allocations[keys[-1]] = discount_amount - allocated
    return allocations


def _sync_parent_status(order, operator=None):
    """子单全部推进到同一阶段后，同步主单聚合状态（主单对外呈现整体进度）。"""
    parent = order.parent_order
    if parent is None or parent.status not in ('confirmed', 'shipped'):
        return
    statuses = set(parent.sub_orders.values_list('status', flat=True)) - {'cancelled'}
    if not statuses:
        return
    if statuses == {'delivered'}:
        target = 'delivered'
    elif statuses <= {'shipped', 'delivered'}:
        target = 'shipped'
    else:
        return
    if target != parent.status:
        transition_order(parent, target, operator=operator, reason='子订单状态全部同步')


def _create_mall_receiver(order, channel_code, receiver):
    if channel_code != 'mall' or not receiver:
        return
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


def _generate_pickup_code():
    """生成 6 位数字自提码（避免与在途自提单重复）。"""
    for _ in range(20):
        code = str(secrets.randbelow(900000) + 100000)
        if not StoreOrder.objects.filter(
            pickup_code=code, pickup_status__in=['pending', 'ready'],
        ).exists():
            return code
    return f'{secrets.randbelow(10 ** 10):010d}'


def _create_store_extension(order, channel_code, store, contact, pickup_code=None):
    """门店渠道订单扩展：自提码 + 联系人（拆单时主/子单共用同一自提码）。"""
    if channel_code != 'store' or store is None:
        return None
    contact = contact or {}
    return StoreOrder.objects.create(
        order=order,
        store=store,
        pickup_code=pickup_code or _generate_pickup_code(),
        contact_name=contact.get('name', ''),
        contact_phone=contact.get('phone', ''),
        remark=contact.get('remark', ''),
    )


def _water_item_snapshot(product):
    """冻结下单时的水业务配置与基础水种，历史订单不随现行配置变化。"""
    from water.models import WaterProductConfig

    config = WaterProductConfig.objects.filter(product=product).first()
    if config is None:
        return None, {}
    base = config.base_product or product
    base_config = config
    if base.pk != product.pk:
        base_config = WaterProductConfig.objects.filter(product=base).first() or config
    snapshot = {
        'water_type': config.water_type,
        'base_product_id': base.pk,
        'base_product_name': base.title,
        'buy_count': config.buy_count,
        'give_buckets': config.give_buckets,
        'total_buckets': config.total_buckets,
        'expire_days': base_config.expire_days,
        'is_bucket_deposit': base_config.is_bucket_deposit,
        'deposit_price': str(base_config.deposit_price),
        'delivery_fee': str(base_config.delivery_fee),
        'min_delivery_buckets': base_config.min_delivery_buckets,
    }
    return base, snapshot


def _create_items_and_lock(order, item_snapshots, warehouse, user):
    """在指定订单下落订单项并写 sale_lock 流水（biz_ref 用该单自身编号）。"""
    for snap in item_snapshots:
        sku = snap['sku']
        product = snap['product']
        specs = [
            {'type': v.spec_type.name, 'value': v.name}
            for v in sku.specs.select_related('spec_type').all()
        ]
        base_product, water_snapshot = _water_item_snapshot(product)
        OrderItem.objects.create(
            order=order,
            product=product,
            sku=sku,
            base_product=base_product,
            water_snapshot=water_snapshot,
            sku_code=sku.code,
            specs_snapshot=specs,
            product_name=product.title,
            product_image=product_image_url(product),
            quantity=snap['quantity'],
            uom=product.uom,
            qty_entered=snap['quantity'],
            qty_converted=snap['quantity'],
            unit_price=snap['unit_price'],
            total_price=snap['total_price'],
        )
        if warehouse:
            record_movement(
                sku=sku, warehouse=warehouse, biz_type='sale_lock',
                locked_quantity=snap['quantity'],
                biz_ref=order.order_number, operator=user,
                remark=f'订单 {order.order_number} 下单锁定',
            )


def _record_settlement_entries(order, to_status):
    """P4-4 结算钩子：入驻商履约单元到达 delivered/refunded 时写台账（幂等；自营与主单容器跳过）。"""
    if to_status == 'delivered':
        from settlement.services import record_sale_entries
        record_sale_entries(order)
    elif to_status == 'refunded':
        from settlement.services import record_refund_entries
        record_refund_entries(order)


def _record_receivable_entries(order, to_status):
    """M3 遗留第 6 项钩子：已收款订单交付后生成应收并自动核销，退款时冲减（幂等）。

    只动业务应收台账，不生成凭证（商城收入/银行分录在 `post_mall_order` 收款制落账）。
    与结算台账同口径：异常直接上抛，不静默跳过（宁可流转失败也不留缺账）。
    """
    if to_status not in ('delivered', 'refunded'):
        return
    from finance.services import sync_mall_delivery_receivable

    sync_mall_delivery_receivable(order)


def transition_order(order, to_status, operator=None, reason=''):
    """通用状态流转：校验合法性 + 落日志与状态历史 + 结算台账。子单流转后聚合同步主单。"""
    valid_next = STATUS_TRANSITIONS.get(order.status, set())
    if to_status not in valid_next:
        raise ValueError(f'不允许从 {order.status} 流转到 {to_status}')

    from_status = order.status
    with transaction.atomic():
        order.status = to_status
        order.save(update_fields=['status', 'updated_at'])
        _log(order, f'{from_status}_to_{to_status}',
             f'订单状态从 {from_status} 变更为 {to_status}', operator)
        OrderStatusHistory.objects.create(
            order=order, from_status=from_status, to_status=to_status,
            operator=operator, reason=reason,
        )
        _record_settlement_entries(order, to_status)
        _record_receivable_entries(order, to_status)
    if order.parent_order_id:
        _sync_parent_status(order, operator=operator)
    return order


def create_order(*, user, validated_items, channel_code='mall', receiver=None,
                 payment_method='', order_type='product', notes='',
                 coupon_user_id=None, extra_fields=None,
                 store=None, store_contact=None,
                 delivery_type=2, deposit_count=None, pickup_store_id=None):
    """创建订单：取号 → 计价 → 分组合并/拆单 → 落单（渠道扩展）→ 库存锁定（sale_lock）。

    validated_items: [{product, sku, quantity}]（由序列化层校验商品状态/可用库存后传入）
    receiver: 商城渠道收货信息 dict（name/phone/province/city/district/detail/postal_code）
    store/store_contact: 门店渠道自提门店与联系人 dict（name/phone/remark）
    拆单（P4-3）：商品归属含多个商家（含自营 None）时，主单为聚合容器、按商家拆子单；
    单组时保持原行为（主单即业务单，直接挂该商家）。
    """
    channel = Channel.objects.filter(code=channel_code, is_active=True).first()
    if channel is None:
        raise ValueError(f'渠道 {channel_code} 不存在或未启用')
    if channel_code == 'mall' and not receiver and not (delivery_type == 1 and pickup_store_id):
        raise ValueError('商城渠道下单必须提供收货信息')
    if channel_code == 'store' and store is None:
        raise ValueError('门店渠道下单必须指定自提门店')

    from water.pricing import quote_water_order, validate_water_delivery

    water_quote = quote_water_order(
        user, validated_items,
        delivery_type=delivery_type, deposit_count=deposit_count,
    )
    validate_water_delivery(water_quote, delivery_type)
    if delivery_type == 1 and not water_quote['is_water']:
        raise ValueError('仅水商品支持网点自提')
    pickup_store = None
    if water_quote['is_water'] and delivery_type == 1:
        from store.models import Store

        pickup_store = Store.objects.filter(
            pk=pickup_store_id, status='open', is_pickup_point=True,
        ).first()
        if pickup_store is None:
            raise ValueError('请选择营业中的自提网点')
    water_delivery_fee = water_quote['delivery_fee']
    water_deposit_amount = water_quote['deposit_amount']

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
    coupon_user = None
    if coupon_user_id:
        from coupon.models import CouponUser
        from coupon.services import evaluate_coupon

        coupon_user = CouponUser.objects.select_related('coupon').filter(
            id=coupon_user_id, user=user,
        ).first()
        if coupon_user is None:
            raise ValueError('优惠券不可用')
        info = evaluate_coupon(coupon_user, total_amount)
        discount_amount = info['discount']

    groups = _group_items_by_merchant(item_snapshots)
    split = len(groups) > 1
    allocations = _allocate_discount(groups, total_amount, discount_amount)
    merchant = None if split or not groups else next(iter(groups.values()))['merchant']

    extra_fields = extra_fields or {}
    pickup_code = _generate_pickup_code() if channel_code == 'store' else None

    with transaction.atomic():
        order = Order.objects.create(
            user=user,
            channel=channel,
            merchant=merchant,
            order_number=order_number,
            total_amount=total_amount,
            discount_amount=discount_amount,
            delivery_fee=water_delivery_fee,
            deposit_amount=water_deposit_amount,
            final_amount=(
                total_amount - discount_amount + water_delivery_fee + water_deposit_amount
            ),
            payment_method=payment_method,
            order_type=order_type,
            notes=notes,
            **scope_kwargs(Order),
            **extra_fields,
        )
        _create_mall_receiver(order, channel_code, receiver)
        _create_store_extension(order, channel_code, store, store_contact, pickup_code)
        if coupon_user is not None:
            from coupon.services import consume_coupon

            consume_coupon(coupon_user, order, total_amount)

        warehouse = _default_warehouse()
        if split:
            for key, group in groups.items():
                group_number = next_number('sale_order')
                group_total = _group_subtotal(group)
                group_discount = allocations[key]
                sub = Order.objects.create(
                    user=user,
                    channel=channel,
                    merchant=group['merchant'],
                    parent_order=order,
                    order_number=group_number,
                    total_amount=group_total,
                    discount_amount=group_discount,
                    final_amount=group_total - group_discount,
                    payment_method=payment_method,
                    order_type=order_type,
                    notes=notes,
                    **scope_kwargs(Order),
                )
                _create_mall_receiver(sub, channel_code, receiver)
                _create_store_extension(sub, channel_code, store, store_contact, pickup_code)
                _create_items_and_lock(sub, group['items'], warehouse, user)
                merchant_label = group['merchant'].name if group['merchant'] else '自营'
                _log(sub, 'created', f'由主订单 {order_number} 自动拆单（{merchant_label}）', user)
                OrderStatusHistory.objects.create(
                    order=sub, from_status='', to_status='pending', operator=user,
                    reason='主订单拆单',
                )
            _log(order, 'created',
                 f'订单创建（{channel.name}），按商家拆分为 {len(groups)} 个子订单，锁定库存待支付', user)
        else:
            _create_items_and_lock(order, item_snapshots, warehouse, user)
            _log(order, 'created', f'订单创建（{channel.name}），锁定库存待支付', user)

        if water_quote['is_water']:
            _create_water_detail(
                order, user, water_quote, validated_items,
                delivery_type=delivery_type, pickup_store=pickup_store,
                receiver=receiver, notes=notes,
            )

        OrderStatusHistory.objects.create(
            order=order, from_status='', to_status='pending', operator=user,
            reason=f'{channel.name}下单',
        )

    return order


def _create_water_detail(order, user, quote, validated_items, *,
                         delivery_type, pickup_store, receiver, notes):
    """下单即生成水业务明细；金额在支付前固定，支付后按明细记押金、生成履约单。"""
    from water_orders.models import WaterOrderDetail

    product = next(
        (item['product'] for item in validated_items
         if item.get('product') and item['product'].pk in {
             line['product_id'] for line in quote['items']
         }),
        None,
    )
    if product is None:
        return None
    region = None
    if pickup_store is None:
        from regions.services import resolve_region

        region = resolve_region(city=(receiver or {}).get('city'))
    detail = WaterOrderDetail.objects.create(
        order=order,
        store=pickup_store or (region.default_store if region else None),
        product=product,
        delivery_type=delivery_type,
        total_buckets=quote['total_buckets'],
        deposit_count=quote['deposit_count'],
        deposit_amount=quote['deposit_amount'],
        delivery_fee=quote['delivery_fee'],
        address_name=(receiver or {}).get('name', ''),
        address_phone=(receiver or {}).get('phone', ''),
        province=(receiver or {}).get('province', ''),
        city=(receiver or {}).get('city', ''),
        district=(receiver or {}).get('district', ''),
        address_detail=(receiver or {}).get('detail', ''),
        remark=notes or '',
        created_by=user,
    )
    return detail


def pay_order(order, *, payment_method=None, operator=None, transaction_id='', remark=''):
    """支付成功：pending → confirmed，库存锁定转为销售出库（sale_out）。

    拆单场景：仅主单收款，支付后各子单一并确认出库（子单不可单独支付）。
    """
    if order.parent_order_id:
        raise ValueError('子订单不可单独支付，请通过主订单支付')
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
        for target in fulfillment_orders(order):
            for item in target.items.select_related('sku').all():
                if warehouse and item.sku_id:
                    record_movement(
                        sku=item.sku, warehouse=warehouse, biz_type='sale_out',
                        quantity=-item.quantity, locked_quantity=-item.quantity,
                        biz_ref=target.order_number, unit_cost=item.sku.cost,
                        operator=operator, remark=f'订单 {target.order_number} 支付出库',
                    )
            if target.pk != order.pk and target.status == 'pending':
                transition_order(target, 'confirmed', operator=operator,
                                 reason=f'主订单 {order.order_number} 支付成功')

        transition_order(order, 'confirmed', operator=operator, reason=remark or '支付成功')
        try:
            from .posting import post_mall_order

            post_mall_order(order)
        except Exception:
            logger.exception('商城订单过账失败 %s', order.order_number)
        from water_orders.services import handle_order_paid

        handle_order_paid(order)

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
    """取消订单（仅待支付）：释放锁定库存（sale_unlock）。拆单主单连带取消子单。"""
    if order.parent_order_id:
        raise ValueError('子订单不可单独取消，请通过主订单取消')
    if order.status != 'pending':
        raise ValueError('只有待处理订单可以取消')

    with transaction.atomic():
        warehouse = _default_warehouse()
        for target in fulfillment_orders(order):
            for item in target.items.select_related('sku').all():
                if warehouse and item.sku_id:
                    record_movement(
                        sku=item.sku, warehouse=warehouse, biz_type='sale_unlock',
                        locked_quantity=-item.quantity,
                        biz_ref=target.order_number, operator=operator,
                        remark=f'订单 {target.order_number} 取消释放',
                    )
            if target.pk != order.pk and target.status == 'pending':
                transition_order(target, 'cancelled', operator=operator,
                                 reason=f'主订单 {order.order_number} 取消')
        transition_order(order, 'cancelled', operator=operator, reason=reason or '取消订单')
        store_ext = getattr(order, 'store', None)
        if store_ext is not None:
            StoreOrder.objects.filter(pickup_code=store_ext.pickup_code).update(
                pickup_status='cancelled',
            )
        from coupon.services import restore_order_coupon

        restore_order_coupon(order)
        from water_orders.services import handle_order_cancelled

        handle_order_cancelled(order)

    return order


def ship_order(order, *, operator=None, remark=''):
    """发货：confirmed → shipped。"""
    return transition_order(order, 'shipped', operator=operator, reason=remark or '发货')


def complete_order(order, *, operator=None, remark=''):
    """完成：confirmed/shipped → delivered。"""
    return transition_order(order, 'delivered', operator=operator, reason=remark or '订单完成')


def _store_extension(order):
    ext = getattr(order, 'store', None)
    if ext is None:
        raise ValueError('该订单不是门店渠道订单')
    return ext


def mark_store_order_ready(order, *, operator=None, remark=''):
    """门店备货完成：confirmed → shipped（待自提），并落自提状态。幂等。"""
    ext = _store_extension(order)
    if ext.pickup_status in ('ready', 'picked_up'):
        return ext
    if order.status != 'confirmed':
        raise ValueError(f'订单状态 {order.get_status_display()} 不允许备货完成')

    subs = sorted(order.sub_orders.all(), key=lambda s: s.id)
    with transaction.atomic():
        for sub in subs:
            if sub.status == 'confirmed':
                transition_order(sub, 'shipped', operator=operator,
                                 reason=remark or f'主订单 {order.order_number} 备货完成')
        order.refresh_from_db(fields=['status'])
        if order.status == 'confirmed':
            transition_order(order, 'shipped', operator=operator, reason=remark or '门店备货完成')
        now = timezone.now()
        for target in fulfillment_orders(order):
            target_ext = getattr(target, 'store', None)
            if target_ext and target_ext.pickup_status not in ('ready', 'picked_up'):
                target_ext.pickup_status = 'ready'
                target_ext.ready_at = now
                target_ext.save(update_fields=['pickup_status', 'ready_at'])
    ext.refresh_from_db()
    return ext


def pickup_store_order(order, *, operator=None, remark=''):
    """到店自提核销：shipped → delivered（已自提）。幂等。"""
    ext = _store_extension(order)
    if ext.pickup_status == 'picked_up':
        return ext
    if order.status != 'shipped':
        raise ValueError(f'订单状态 {order.get_status_display()} 不允许自提核销')

    subs = sorted(order.sub_orders.all(), key=lambda s: s.id)
    now = timezone.now()
    with transaction.atomic():
        for sub in subs:
            if sub.status == 'shipped':
                transition_order(sub, 'delivered', operator=operator,
                                 reason=remark or f'主订单 {order.order_number} 自提核销')
        order.refresh_from_db(fields=['status'])
        if order.status == 'shipped':
            transition_order(order, 'delivered', operator=operator, reason=remark or '到店自提核销')
        for target in fulfillment_orders(order):
            target_ext = getattr(target, 'store', None)
            if target_ext and target_ext.pickup_status != 'picked_up':
                target_ext.pickup_status = 'picked_up'
                target_ext.picked_up_at = now
                target_ext.picked_up_by = operator
                target_ext.save(update_fields=['pickup_status', 'picked_up_at', 'picked_up_by'])
    ext.refresh_from_db()
    return ext


def refund_order(order, *, operator=None, reason=''):
    """退款完成：confirmed/shipped/delivered → refunded。拆单主单连带子单退款。"""
    if order.status not in ('confirmed', 'shipped', 'delivered'):
        raise ValueError(f'订单状态 {order.status} 不允许退款')
    with transaction.atomic():
        for target in fulfillment_orders(order):
            if target.pk != order.pk and target.status in ('confirmed', 'shipped', 'delivered'):
                transition_order(target, 'refunded', operator=operator, reason=reason or '退款完成')
        transition_order(order, 'refunded', operator=operator, reason=reason or '退款完成')
        from coupon.services import restore_order_coupon

        restore_order_coupon(order)
        try:
            from .posting import reverse_mall_order

            reverse_mall_order(order)
        except Exception:
            logger.exception('商城订单退款冲销失败 %s', order.order_number)
        from water_orders.services import handle_order_refunded

        handle_order_refunded(order)
    return order


def return_order_stock(order, *, operator=None, reason=''):
    """售后退货回库：按履约单元写 refund_in 流水（仅退货退款场景调用）。"""
    warehouse = _default_warehouse()
    movements = []
    with transaction.atomic():
        for target in fulfillment_orders(order):
            for item in target.items.select_related('sku').all():
                if warehouse and item.sku_id:
                    movements.append(record_movement(
                        sku=item.sku, warehouse=warehouse, biz_type='refund_in',
                        quantity=item.quantity,
                        biz_ref=target.order_number, unit_cost=item.sku.cost,
                        operator=operator, remark=f'订单 {target.order_number} 售后退货回库',
                    ))
    return movements
