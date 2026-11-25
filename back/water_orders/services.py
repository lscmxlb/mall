from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction

from distribution import services as distribution_services
from distribution.models import BrokerageLog, BrokerageLogStatus, SpreadRelation
from orders.models import Order
from orders.services import fulfillment_orders
from regions.services import resolve_region
from stored_card import services as card_services
from water import services as water_services
from water.models import (
    BucketDeposit, TicketAccount, TicketLog, TicketType, WaterProductConfig,
)
from water_delivery import services as delivery_services
from water_delivery.models import DeliveryOrder, DeliveryStatus, DeliveryType
from water_split import services as split_services
from water_split.models import SplitOrder, SplitOrderStatus

from .models import WaterOrderDetail

WRITABLE_FIELDS = (
    'store', 'product', 'delivery_type', 'total_buckets', 'prepaid_buckets',
    'deposit_count', 'deposit_amount', 'delivery_fee', 'address_name',
    'address_phone', 'province', 'city', 'district', 'address_detail',
    'lat', 'lng', 'floor', 'has_elevator', 'pay_type', 'stored_card_face', 'remark',
)


def _base_product_for(product):
    if product is None:
        return None
    config = WaterProductConfig.objects.filter(product=product).first()
    return config.ticket_product if config else product


def _infer_buckets(order, product):
    item = order.items.filter(product=product).first() if product else None
    if item is None:
        return 0, 0
    config = WaterProductConfig.objects.filter(product=product, status=True).first()
    quantity = item.quantity or 1
    if config is None:
        return quantity, quantity
    paid = max(config.buy_count, config.total_buckets - config.give_buckets) * quantity
    return paid, config.total_buckets * quantity


def _apply_receiver(detail, order):
    mall = getattr(order, 'mall', None)
    if mall is None:
        return
    detail.address_name = detail.address_name or mall.receiver_name
    detail.address_phone = detail.address_phone or mall.receiver_phone
    detail.province = detail.province or mall.province
    detail.city = detail.city or mall.city
    detail.district = detail.district or mall.district
    detail.address_detail = detail.address_detail or mall.detail


@transaction.atomic
def prepare_water_order(order, *, actor=None, **data):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != 'pending':
        raise ValueError('仅待支付订单可以设置水业务明细')
    if actor is not None and not getattr(actor, 'is_staff', False) and order.user_id != getattr(actor, 'pk', None):
        raise ValueError('无权操作该订单')
    product = data.get('product')
    face = data.get('stored_card_face')
    if product is not None and not order.items.filter(product=product).exists():
        raise ValueError('水商品必须属于该订单')
    if face is not None and face.product_id and not order.items.filter(product_id=face.product_id).exists():
        raise ValueError('储值卡面额档关联商品必须属于该订单')

    detail, created = WaterOrderDetail.objects.select_for_update().get_or_create(
        order=order,
        defaults={'created_by': actor},
    )
    for field in WRITABLE_FIELDS:
        if field in data and data[field] is not None:
            setattr(detail, field, data[field])
    if detail.product is None:
        first_item = order.items.filter(product__isnull=False).select_related('product').first()
        detail.product = first_item.product if first_item else None
    paid, total = _infer_buckets(order, detail.product)
    if not detail.total_buckets:
        detail.total_buckets = total or paid
    if detail.store is None:
        mall = getattr(order, 'mall', None)
        region = resolve_region(city=mall.city if mall else None)
        if region is not None:
            detail.store = region.default_store
    _apply_receiver(detail, order)
    detail.save()
    return detail, created


def _ensure_tickets(order, targets):
    spreader_id = SpreadRelation.objects.filter(
        user=order.user,
    ).values_list('spreader_id', flat=True).first()
    spreader = (
        get_user_model().objects.filter(pk=spreader_id).first()
        if spreader_id else None
    )
    is_new = not TicketAccount.objects.filter(user=order.user).exists()
    for target in targets:
        for item in target.items.select_related('product'):
            config = WaterProductConfig.objects.filter(product=item.product, status=True).first()
            if config is None or config.water_type == 3:
                continue
            base_product = config.base_product or item.product
            if base_product is None:
                continue
            base_config = (
                config if base_product.pk == item.product_id
                else WaterProductConfig.objects.filter(product=base_product).first()
            )
            valid_days = (base_config or config).expire_days
            quantity = item.quantity or 1
            paid_buckets = max(config.buy_count, config.total_buckets - config.give_buckets) * quantity
            gift_buckets = config.give_buckets * quantity
            total_buckets = paid_buckets + gift_buckets
            if paid_buckets > 0:
                amount = Decimal('0')
                if total_buckets:
                    amount = item.total_price * Decimal(paid_buckets) / Decimal(total_buckets)
                water_services.buy_ticket(
                    order.user, base_product, paid_buckets, order_id=target.pk,
                    amount=amount, valid_days=valid_days, source_id=item.pk,
                )
            if gift_buckets > 0:
                water_services.gift_ticket(
                    order.user, base_product, gift_buckets, order_id=target.pk,
                    remark=f'订单 {target.order_number} 买赠', source_id=item.pk,
                )
            if spreader is not None and paid_buckets > 0:
                distribution_services.apply_order_commission(
                    spreader, base_product,
                    buckets=paid_buckets,
                    base_amount=item.total_price,
                    is_new=is_new,
                    order_sn=target.order_number,
                    order_id=target.pk,
                )


def _create_delivery_for_detail(detail, order):
    if detail.delivery_order_id:
        return detail.delivery_order
    existing = DeliveryOrder.objects.filter(order=order).first()
    if existing:
        detail.delivery_order = existing
        detail.save(update_fields=['delivery_order', 'updated_at'])
        return existing
    total_buckets = detail.total_buckets
    if not total_buckets and detail.product_id:
        _, total_buckets = _infer_buckets(order, detail.product)
    if not total_buckets:
        return None

    region = resolve_region(city=detail.city or (detail.store.city if detail.store else None))
    store = detail.store or (region.default_store if region else None)
    mall = getattr(order, 'mall', None)
    address_name = detail.address_name or (mall.receiver_name if mall else '')
    address_phone = detail.address_phone or (mall.receiver_phone if mall else '')
    province = detail.province or (mall.province if mall else '')
    city = detail.city or (mall.city if mall else '')
    district = detail.district or (mall.district if mall else '')
    address_detail = detail.address_detail or (mall.detail if mall else '')
    product_name = detail.product.title if detail.product else ''
    delivery_product = _base_product_for(detail.product)
    delivery = DeliveryOrder.objects.create(
        order_sn=delivery_services.generate_order_sn(),
        user=order.user,
        order=order,
        store=store,
        region=region,
        address_name=address_name,
        address_phone=address_phone,
        province=province,
        city=city,
        district=district,
        address_detail=address_detail,
        lat=detail.lat,
        lng=detail.lng,
        total_buckets=total_buckets,
        prepaid_deduct_buckets=min(detail.prepaid_buckets, total_buckets),
        delivery_fee=detail.delivery_fee,
        delivery_type=detail.delivery_type,
        pickup_code=(
            delivery_services.generate_pickup_code()
            if detail.delivery_type == DeliveryType.PICKUP else ''
        ),
        pay_type=detail.pay_type,
        status=DeliveryStatus.PENDING,
        deposit_amount=detail.deposit_amount,
        total_amount=order.final_amount,
        product=delivery_product,
        product_name=delivery_product.title if delivery_product else product_name,
        floor=detail.floor,
        has_elevator=detail.has_elevator,
        remark=detail.remark,
    )
    detail.delivery_order = delivery
    detail.save(update_fields=['delivery_order', 'updated_at'])
    return delivery


def _sync_detail(detail, order):
    if detail.stored_card_face_id:
        card_services.issue_online_card(
            detail.stored_card_face, order.pk, order.user,
        )
    if detail.deposit_count > 0 and detail.deposit_amount > 0:
        exists = BucketDeposit.objects.filter(
            user=order.user, order_id=order.pk,
        ).exists()
        if not exists:
            water_services.record_deposit_payment(
                order.user,
                count=detail.deposit_count,
                amount=detail.deposit_amount,
                order_id=order.pk,
                pay_type=order.payment_method,
                pay_order_id_text=order.order_number,
                remark=f'订单 {order.order_number} 押金',
            )
    _create_delivery_for_detail(detail, order)


def handle_order_paid(order):
    order = Order.objects.select_for_update().get(pk=order.pk)
    targets = fulfillment_orders(order)
    target_ids = [target.pk for target in targets]
    _ensure_tickets(order, targets)
    # 只用 of=('self',) 锁本表：select_related 的外连接侧在 PG 上不允许加 FOR UPDATE。
    for detail in WaterOrderDetail.objects.select_for_update(of=('self',)).select_related(
        'store', 'product', 'stored_card_face', 'delivery_order',
    ).filter(order_id__in=target_ids):
        _sync_detail(detail, order)


def _reverse_tickets(target_ids, order):
    logs = TicketLog.objects.select_related('account__product').filter(
        order_id__in=target_ids,
        type__in=[TicketType.BUY, TicketType.GIFT],
        change_buckets__gt=0,
    )
    for log in logs:
        water_services.refund_ticket(
            log.user, log.account.product, log.change_buckets,
            order_id=log.order_id, source_id=log.pk,
            remark=f'订单 {order.order_number} 退款扣回',
        )


def _cancel_delivery(detail, order):
    delivery = detail.delivery_order
    if delivery is None:
        delivery = DeliveryOrder.objects.filter(order=order).first()
    if delivery and delivery.status not in DeliveryStatus.TERMINAL:
        delivery_services.cancel_order(delivery, remark=f'订单 {order.order_number} 退款')


def _void_card(order):
    from stored_card.models import CardStatus, StoredCard

    card = StoredCard.objects.filter(pay_order_id=order.pk).first()
    if card and card.status == CardStatus.PENDING:
        card_services.void_card(card, remark=f'订单 {order.order_number} 退款')


def _refund_split(order, target_ids):
    for split in SplitOrder.objects.filter(order_id__in=target_ids):
        if split.status == SplitOrderStatus.REFUNDED:
            continue
        split_services.refund_split_order(
            split, refund_price=split.total_amount,
            order_pay_price=split.total_amount, refund_id=0,
        )


def _clawback_commissions(order, target_ids):
    logs = BrokerageLog.objects.filter(
        source_type='order', source_id__in=target_ids,
        status=BrokerageLogStatus.VALID, number__gt=0,
    )
    for log in logs:
        distribution_services.clawback_commission(
            log.user, log.number, order_sn=log.order_sn or order.order_number,
            refund_ref=f'order-{order.pk}', refund_id=order.pk,
        )


def handle_order_refunded(order):
    order = Order.objects.select_for_update().get(pk=order.pk)
    targets = fulfillment_orders(order)
    target_ids = [target.pk for target in targets]
    _reverse_tickets(target_ids, order)
    for detail in WaterOrderDetail.objects.select_for_update().filter(order_id__in=target_ids):
        _cancel_delivery(detail, order)
    _void_card(order)
    _refund_split(order, target_ids)
    _clawback_commissions(order, target_ids)


def handle_order_cancelled(order):
    order = Order.objects.select_for_update().get(pk=order.pk)
    target_ids = [target.pk for target in fulfillment_orders(order)]
    for detail in WaterOrderDetail.objects.select_for_update().filter(order_id__in=target_ids):
        _cancel_delivery(detail, order)