"""采购单服务层：状态机 + 收货入库（purchase_in 流水）。

状态机：draft → confirmed →（多次收货）partial_received → received；draft/confirmed 未收货可 cancelled。
D19 出厂默认免审：confirm 即确认；审批策略接入（ApprovalPolicy）在 P2-4 挂到 confirm 入口。
库存变更统一经 warehouse.services.record_movement 落流水，本层不直改 WarehouseGoods。
"""
from django.db import transaction
from django.utils import timezone

from core.services import next_number
from warehouse.models import Warehouse
from warehouse.services import record_movement

from .models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderLog

STATUS_TRANSITIONS = {
    'draft': {'confirmed', 'cancelled'},
    'confirmed': {'received', 'cancelled'},
    'partial_received': {'received'},
}

SUPPLIER_TYPES = ('supplier', 'both')


def _default_warehouse():
    return Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()


def _log(order, action, description='', operator=None):
    return PurchaseOrderLog.objects.create(
        order=order, user=operator, action=action, description=description,
    )


def _validate_partner(partner):
    if partner is None:
        raise ValueError('供应商不能为空')
    if partner.type not in SUPPLIER_TYPES:
        raise ValueError('所选往来单位不是供应商/既供又客类型')
    if not partner.is_active:
        raise ValueError('供应商已停用，不能用于采购')


def _validate_items(items):
    if not items:
        raise ValueError('采购单至少需要一条明细')
    seen = set()
    for item in items:
        sku = item.get('sku')
        quantity = item.get('quantity')
        unit_price = item.get('unit_price')
        if sku is None:
            raise ValueError('明细必须指定 SKU')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('采购数量必须为正整数')
        if unit_price is None or unit_price < 0:
            raise ValueError('采购单价不能为负')
        if sku.id in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.id)


@transaction.atomic
def create_order(*, partner, items, operator=None, warehouse=None,
                 order_date=None, expected_date=None, note=''):
    """创建采购单（草稿）：D20 取号 → 落单明细 → 计算金额。"""
    _validate_partner(partner)
    _validate_items(items)

    warehouse = warehouse or _default_warehouse()
    if warehouse is None:
        raise ValueError('没有可用仓库，请先创建仓库')

    order = PurchaseOrder.objects.create(
        code=next_number('purchase_order'),
        partner=partner,
        warehouse=warehouse,
        order_date=order_date or timezone.localdate(),
        expected_date=expected_date,
        note=note or '',
        created_by=operator,
    )
    total = 0
    for item in items:
        PurchaseOrderItem.objects.create(
            order=order, sku=item['sku'],
            quantity=item['quantity'], unit_price=item['unit_price'],
        )
        total += item['unit_price'] * item['quantity']
    order.total_amount = total
    order.save(update_fields=['total_amount', 'updated_at'])

    _log(order, 'created', f'创建采购单 {order.code}，金额 {total}', operator)
    return order


@transaction.atomic
def update_order(order, *, operator=None, partner=None, items=None, warehouse=None,
                 order_date=None, expected_date=None, note=None):
    """编辑采购单（仅草稿）：主档字段 + 明细整体替换。"""
    if order.status != PurchaseOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的采购单可以编辑')
    if partner is not None:
        _validate_partner(partner)
        order.partner = partner
    if warehouse is not None:
        order.warehouse = warehouse
    if order_date is not None:
        order.order_date = order_date
    if expected_date is not None:
        order.expected_date = expected_date
    if note is not None:
        order.note = note
    if items is not None:
        _validate_items(items)
        order.items.all().delete()
        for item in items:
            PurchaseOrderItem.objects.create(
                order=order, sku=item['sku'],
                quantity=item['quantity'], unit_price=item['unit_price'],
            )
        order.total_amount = sum(i['unit_price'] * i['quantity'] for i in items)
    order.save()
    _log(order, 'updated', f'编辑采购单 {order.code}', operator)
    return order


@transaction.atomic
def confirm_order(order, operator=None):
    """确认采购单（draft → confirmed）。P2-4 在此挂审批策略。"""
    if 'confirmed' not in STATUS_TRANSITIONS.get(order.status, set()):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能确认')
    order.status = PurchaseOrder.Status.CONFIRMED
    order.confirmed_at = timezone.now()
    order.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    _log(order, 'confirmed', f'采购单 {order.code} 已确认', operator)
    return order


@transaction.atomic
def receive_order(order, receive_items, operator=None):
    """收货入库：逐条累计收货并写 purchase_in 流水，同步计提应付（D9），全部收满转 received。

    receive_items: [{'item_id': int, 'quantity': int}]，数量为正整数且不得超过未收数。
    """
    if order.status not in (PurchaseOrder.Status.CONFIRMED, PurchaseOrder.Status.PARTIAL_RECEIVED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能收货')

    items_by_id = {item.id: item for item in order.items.all()}
    if not receive_items:
        raise ValueError('请提供收货明细')

    received_now = []
    received_value = 0
    for entry in receive_items:
        item = items_by_id.get(entry.get('item_id'))
        if item is None:
            raise ValueError(f'收货明细包含不属于本单的条目：{entry.get("item_id")}')
        quantity = entry.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('收货数量必须为正整数')
        if item.received_quantity + quantity > item.quantity:
            raise ValueError(
                f'{item.sku.code} 收货数量超出未收数'
                f'（未收 {item.unreceived_quantity}，本次 {quantity}）'
            )

        record_movement(
            sku=item.sku, warehouse=order.warehouse, biz_type='purchase_in',
            quantity=quantity, unit_cost=item.unit_price, biz_ref=order.code,
            operator=operator, remark=f'采购入库 {order.code}',
        )
        item.received_quantity += quantity
        item.save(update_fields=['received_quantity'])
        received_now.append(f'{item.sku.code} x{quantity}')
        received_value += item.unit_price * quantity

    from finance.services import accrue_payable
    accrue_payable(order, received_value, operator=operator)

    if order.all_received:
        order.status = PurchaseOrder.Status.RECEIVED
        order.received_at = timezone.now()
        order.save(update_fields=['status', 'received_at', 'updated_at'])
        _log(order, 'received', f'收货完成：{", ".join(received_now)}', operator)
    else:
        order.status = PurchaseOrder.Status.PARTIAL_RECEIVED
        order.save(update_fields=['status', 'updated_at'])
        _log(order, 'partially_received', f'部分收货：{", ".join(received_now)}', operator)
    return order


@transaction.atomic
def cancel_order(order, operator=None, reason=''):
    """取消采购单：draft/confirmed 且无任何收货记录。"""
    if order.status not in (PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.CONFIRMED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能取消')
    if order.items.filter(received_quantity__gt=0).exists():
        raise ValueError('已有收货记录的采购单不能取消')
    order.status = PurchaseOrder.Status.CANCELLED
    order.cancelled_at = timezone.now()
    order.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    _log(order, 'cancelled', f'取消采购单 {order.code}' + (f'：{reason}' if reason else ''), operator)
    return order


@transaction.atomic
def delete_order(order):
    """删除采购单：仅草稿且无收货记录（日志随单级联删除）。"""
    if order.status != PurchaseOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的采购单可以删除')
    order.delete()
