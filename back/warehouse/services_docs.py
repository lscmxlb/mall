"""M2 库存单据服务：出入库/盘点/调拨单据的创建、校验、执行与冲销。

单据是流水的「因」，流水是单据的「果」：complete 时逐行调用 record_movement，
库存数量仍只有 warehouse.services.record_movement 一个写入口。
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from core.services import next_number

from . import costing
from .models import (
    InOut, InOutConfirm, InOutConfirmLine, InOutLine, Inventory, InventoryLine,
    Locator, Lot, Movement, MovementConfirm, MovementConfirmLine, MovementLine,
    SerialControl, StockMovement, WarehouseGoods,
)
from .services import record_movement, stock_summary

RECEIPT_BIZ = {
    InOut.Type.PURCHASE_RECEIPT: 'purchase_in',
    InOut.Type.CUSTOMER_RETURN: 'refund_in',
    InOut.Type.OTHER_RECEIPT: 'other_in',
}
ISSUE_BIZ = {
    InOut.Type.SALES_ISSUE: 'sale_out',
    InOut.Type.SUPPLIER_RETURN: 'supplier_return_out',
    InOut.Type.OTHER_ISSUE: 'other_out',
}


def _scope(model, operator):
    from roles.data_scope import scope_kwargs

    return scope_kwargs(model, operator)


def _get_locator(warehouse, locator_id):
    if not locator_id:
        return None
    locator = Locator.objects.filter(pk=locator_id, warehouse=warehouse).first()
    if locator is None:
        raise ValueError(f'库位不存在或不属于仓库 {warehouse.code}：{locator_id}')
    return locator


def _get_lot(sku, lot_id):
    if not lot_id:
        return None
    lot = Lot.objects.filter(pk=lot_id, sku=sku).first()
    if lot is None:
        raise ValueError(f'批次不存在或不属于 SKU {sku.code}：{lot_id}')
    return lot


def _check_serial_codes(sku, quantity, serial_no, is_receipt):
    """序列号校验/生成：入库可自动取号，出库必须指定且数量一致。"""
    product = sku.product
    if not getattr(product, 'track_serial', False):
        return serial_no or ''
    codes = [code.strip() for code in (serial_no or '').split(',') if code.strip()]
    if is_receipt:
        if codes and len(codes) != quantity:
            raise ValueError(f'序列号数量({len(codes)})与入库数量({quantity})不一致')
        if not codes:
            ctrl = SerialControl.objects.filter(product=product, is_active=True).first()
            if ctrl is None:
                ctrl = SerialControl.objects.create(product=product, prefix='SN')
            codes = [ctrl.next_code() for _ in range(quantity)]
        return ','.join(codes)
    if not codes:
        raise ValueError('该商品启用序列号管理，出库必须指定序列号')
    if len(codes) != quantity:
        raise ValueError(f'序列号数量({len(codes)})与出库数量({quantity})不一致')
    return ','.join(codes)


# ---------------------------------------------------------------------------
# 出入库单
# ---------------------------------------------------------------------------

@transaction.atomic
def create_inout(*, io_type, doc_date, warehouse, lines, operator=None,
                 partner=None, source_doc='', description=''):
    if io_type not in dict(InOut.Type.choices):
        raise ValueError(f'未知出入库类型：{io_type}')
    if not lines:
        raise ValueError('出入库单至少需要一行明细')
    doc = InOut.objects.create(
        doc_no=next_number('inout'), io_type=io_type, doc_date=doc_date,
        warehouse=warehouse, partner=partner, source_doc=source_doc,
        description=description, created_by=operator,
        **_scope(InOut, operator),
    )
    for index, row in enumerate(lines, start=1):
        quantity = row.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('明细数量必须为正整数')
        InOutLine.objects.create(
            inout=doc, line_no=index, sku=row['sku'], quantity=quantity,
            locator=_get_locator(warehouse, row.get('locator_id')),
            lot=_get_lot(row['sku'], row.get('lot_id')),
            attribute_instance=row.get('attribute_instance'),
            serial_no=row.get('serial_no', '') or '',
            unit_cost=row.get('unit_cost'),
            description=row.get('description', '') or '',
        )
    return doc


@transaction.atomic
def update_inout(doc, *, lines=None, doc_date=None, partner=None, description=None):
    doc = InOut.objects.select_for_update().get(pk=doc.pk)
    if doc.doc_status != 'DR':
        raise ValueError('仅草稿状态的出入库单可以修改')
    if doc_date is not None:
        doc.doc_date = doc_date
    if partner is not None:
        doc.partner = partner
    if description is not None:
        doc.description = description
    doc.save()
    if lines is not None:
        if not lines:
            raise ValueError('出入库单至少需要一行明细')
        doc.lines.all().delete()
        for index, row in enumerate(lines, start=1):
            quantity = row.get('quantity')
            if not isinstance(quantity, int) or quantity <= 0:
                raise ValueError('明细数量必须为正整数')
            InOutLine.objects.create(
                inout=doc, line_no=index, sku=row['sku'], quantity=quantity,
                locator=_get_locator(doc.warehouse, row.get('locator_id')),
                lot=_get_lot(row['sku'], row.get('lot_id')),
                attribute_instance=row.get('attribute_instance'),
                serial_no=row.get('serial_no', '') or '',
                unit_cost=row.get('unit_cost'),
                description=row.get('description', '') or '',
            )
    return doc


def validate_inout(doc):
    lines = list(doc.lines.select_related('sku__product', 'lot', 'locator'))
    if not lines:
        raise ValueError('出入库单至少需要一行明细')
    for line in lines:
        if line.quantity <= 0:
            raise ValueError(f'第 {line.line_no} 行数量必须大于 0')
        if line.serial_no:
            _check_serial_codes(
                line.sku, line.remaining_quantity, line.serial_no, doc.is_receipt,
            )


def _apply_inout_line(doc, line, quantity, operator=None, locator=None, lot=None,
                      serial_no=''):
    """执行一行库存变动；返回流水。"""
    if quantity <= 0:
        return None
    biz_type = RECEIPT_BIZ.get(doc.io_type) if doc.is_receipt else ISSUE_BIZ.get(doc.io_type)
    if biz_type is None:
        raise ValueError(f'未知出入库类型：{doc.io_type}')
    serial = _check_serial_codes(line.sku, quantity, serial_no or line.serial_no, doc.is_receipt)
    movement = record_movement(
        sku=line.sku, warehouse=doc.warehouse, biz_type=biz_type,
        quantity=quantity if doc.is_receipt else -quantity,
        biz_ref=doc.source_doc or doc.doc_no, unit_cost=line.unit_cost,
        operator=operator, remark=f'{doc.get_io_type_display()} {doc.doc_no}',
        locator=locator or line.locator, lot=lot if lot is not None else line.lot,
        attribute_instance=line.attribute_instance, serial_no=serial,
    )
    line.confirmed_quantity += quantity
    fields = ['confirmed_quantity']
    if line.unit_cost is None and movement.unit_cost is not None:
        line.unit_cost = movement.unit_cost
        fields.append('unit_cost')
    line.save(update_fields=fields)
    if doc.is_receipt and not line.serial_no and serial:
        line.serial_no = serial
        line.save(update_fields=['serial_no'])
    return movement


def apply_inout(doc, operator=None):
    """完成出入库单：处理尚未确认的剩余数量（支持先经确认单分批）。"""
    doc = InOut.objects.select_for_update().get(pk=doc.pk)
    for line in doc.lines.select_related('sku__product', 'lot', 'locator').order_by('line_no', 'id'):
        remaining = line.remaining_quantity
        if remaining <= 0:
            continue
        _apply_inout_line(doc, line, remaining, operator=operator)
    doc.completed_at = doc.completed_at or timezone.now()
    doc.save(update_fields=['completed_at', 'updated_at'])
    return doc


def reverse_inout_stock(doc, operator=None, reason=''):
    """作废/冲销已完成的出入库单：按已确认数量反向落流水。"""
    doc = InOut.objects.select_for_update().get(pk=doc.pk)
    if doc.completed_at is None:
        return []
    movements = []
    for line in doc.lines.select_related('sku__product', 'lot', 'locator').order_by('line_no', 'id'):
        if line.confirmed_quantity <= 0:
            continue
        movements.append(record_movement(
            sku=line.sku, warehouse=doc.warehouse, biz_type='reverse',
            quantity=-line.confirmed_quantity if doc.is_receipt else line.confirmed_quantity,
            biz_ref=doc.doc_no, unit_cost=line.unit_cost,
            operator=operator, remark=f'{reason}反向 {doc.doc_no}',
            locator=line.locator, lot=line.lot,
            attribute_instance=line.attribute_instance, serial_no=line.serial_no,
        ))
        line.confirmed_quantity = 0
        line.save(update_fields=['confirmed_quantity'])
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    from .posting import reverse_posting

    reverse_posting(doc)
    return movements


# ---------------------------------------------------------------------------
# 出入库确认单（分批）
# ---------------------------------------------------------------------------

@transaction.atomic
def create_inout_confirm(*, inout, doc_date, lines, operator=None, description=''):
    if inout.doc_status in ('VO', 'RE'):
        raise ValueError('已作废/冲销的出入库单不能确认')
    if not lines:
        raise ValueError('确认单至少需要一行明细')
    doc = InOutConfirm.objects.create(
        doc_no=next_number('inout_confirm'), inout=inout, doc_date=doc_date,
        description=description, created_by=operator, **_scope(InOutConfirm, operator),
    )
    for row in lines:
        line = inout.lines.filter(pk=row['inout_line_id']).first()
        if line is None:
            raise ValueError(f'确认行不属于该出入库单：{row.get("inout_line_id")}')
        quantity = row.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('确认数量必须为正整数')
        InOutConfirmLine.objects.create(
            inout_confirm=doc, inout_line=line, quantity=quantity,
            locator=_get_locator(inout.warehouse, row.get('locator_id')) if row.get('locator_id') else None,
            lot=_get_lot(line.sku, row.get('lot_id')) if row.get('lot_id') else None,
            serial_no=row.get('serial_no', '') or '',
        )
    return doc


def validate_inout_confirm(doc):
    lines = list(doc.lines.select_related('inout_line'))
    if not lines:
        raise ValueError('确认单至少需要一行明细')
    for line in lines:
        if line.quantity > line.inout_line.remaining_quantity:
            raise ValueError(
                f'确认数量超出未确认数（行 {line.inout_line.line_no}：'
                f'未确认 {line.inout_line.remaining_quantity}，本次 {line.quantity}）'
            )


def apply_inout_confirm(doc, operator=None):
    doc = InOutConfirm.objects.select_for_update().get(pk=doc.pk)
    inout = doc.inout
    for line in doc.lines.select_related('inout_line__sku__product', 'inout_line__lot', 'lot').order_by('id'):
        _apply_inout_line(
            inout, line.inout_line, line.quantity, operator=operator,
            locator=line.locator, lot=line.lot, serial_no=line.serial_no,
        )
    doc.completed_at = timezone.now()
    doc.save(update_fields=['completed_at', 'updated_at'])
    if not inout.lines.filter(confirmed_quantity__lt=F('quantity')).exists():
        inout.completed_at = inout.completed_at or timezone.now()
        inout.save(update_fields=['completed_at', 'updated_at'])
    return doc


def reverse_inout_confirm(doc, operator=None, reason=''):
    doc = InOutConfirm.objects.select_for_update().get(pk=doc.pk)
    if doc.completed_at is None:
        return []
    inout = doc.inout
    movements = []
    for line in doc.lines.select_related('inout_line__sku__product', 'inout_line__lot', 'lot').order_by('id'):
        movements.append(record_movement(
            sku=line.inout_line.sku, warehouse=inout.warehouse, biz_type='reverse',
            quantity=-line.quantity if inout.is_receipt else line.quantity,
            biz_ref=doc.doc_no, unit_cost=line.inout_line.unit_cost,
            operator=operator, remark=f'{reason}反向确认 {doc.doc_no}',
            locator=line.locator or line.inout_line.locator,
            lot=line.lot if line.lot is not None else line.inout_line.lot,
            serial_no=line.serial_no or line.inout_line.serial_no,
        ))
        line.inout_line.confirmed_quantity = max(
            line.inout_line.confirmed_quantity - line.quantity, 0)
        line.inout_line.save(update_fields=['confirmed_quantity'])
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    from .posting import reverse_posting

    reverse_posting(doc)
    return movements


# ---------------------------------------------------------------------------
# 盘点单
# ---------------------------------------------------------------------------

def _book_quantity(warehouse, sku, locator=None, lot=None):
    qs = WarehouseGoods.objects.filter(warehouse=warehouse, sku=sku)
    if locator is not None:
        qs = qs.filter(locator=locator)
    if lot is not None:
        qs = qs.filter(lot=lot)
    return qs.aggregate(total=Sum('quantity'))['total'] or 0


@transaction.atomic
def create_inventory(*, doc_date, warehouse, lines, operator=None, description=''):
    if not lines:
        raise ValueError('盘点单至少需要一行明细')
    doc = Inventory.objects.create(
        doc_no=next_number('inventory'), doc_date=doc_date, warehouse=warehouse,
        description=description, created_by=operator, frozen_at=timezone.now(),
        **_scope(Inventory, operator),
    )
    for index, row in enumerate(lines, start=1):
        sku = row['sku']
        locator = _get_locator(warehouse, row.get('locator_id'))
        lot = _get_lot(sku, row.get('lot_id'))
        book = row.get('book_quantity')
        if book is None:
            book = _book_quantity(warehouse, sku, locator, lot)
        InventoryLine.objects.create(
            inventory=doc, line_no=index, sku=sku, locator=locator, lot=lot,
            attribute_instance=row.get('attribute_instance'),
            book_quantity=int(book), counted_quantity=int(row.get('counted_quantity') or 0),
            unit_cost=row.get('unit_cost'),
        )
    return doc


def validate_inventory(doc):
    lines = list(doc.lines.select_related('sku__product'))
    if not lines:
        raise ValueError('盘点单至少需要一行明细')
    if doc.frozen_at is None:
        raise ValueError('盘点单必须先冻结账面数量')


def apply_inventory(doc, operator=None):
    """完成盘点：按实盘-账面差异逐行写盘盈/盘亏流水。"""
    doc = Inventory.objects.select_for_update().get(pk=doc.pk)
    for line in doc.lines.select_related('sku__product', 'lot', 'locator').order_by('line_no', 'id'):
        diff = line.counted_quantity - line.book_quantity
        if diff == 0:
            continue
        unit_cost = line.unit_cost
        if unit_cost is None:
            unit_cost = costing.current_unit_cost(doc.warehouse, line.sku, line.lot)
        movement = record_movement(
            sku=line.sku, warehouse=doc.warehouse,
            biz_type='inventory_gain' if diff > 0 else 'inventory_loss',
            quantity=diff, biz_ref=doc.doc_no, unit_cost=unit_cost,
            operator=operator, remark=f'盘点 {doc.doc_no}',
            locator=line.locator, lot=line.lot,
            attribute_instance=line.attribute_instance,
        )
        if line.unit_cost is None and movement.unit_cost is not None:
            line.unit_cost = movement.unit_cost
        line.applied_quantity = diff
        line.book_quantity = line.counted_quantity
        line.save(update_fields=['applied_quantity', 'book_quantity', 'unit_cost'])
    doc.completed_at = timezone.now()
    doc.save(update_fields=['completed_at', 'updated_at'])
    return doc


def reverse_inventory_stock(doc, operator=None, reason=''):
    doc = Inventory.objects.select_for_update().get(pk=doc.pk)
    if doc.completed_at is None:
        return []
    movements = []
    for line in doc.lines.select_related('sku__product', 'lot', 'locator').order_by('line_no', 'id'):
        if not line.applied_quantity:
            continue
        movements.append(record_movement(
            sku=line.sku, warehouse=doc.warehouse, biz_type='reverse',
            quantity=-line.applied_quantity, biz_ref=doc.doc_no, unit_cost=line.unit_cost,
            operator=operator, remark=f'{reason}反向盘点 {doc.doc_no}',
            locator=line.locator, lot=line.lot,
            attribute_instance=line.attribute_instance,
        ))
        line.book_quantity -= line.applied_quantity
        line.applied_quantity = 0
        line.save(update_fields=['applied_quantity', 'book_quantity'])
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    from .posting import reverse_posting

    reverse_posting(doc)
    return movements


# ---------------------------------------------------------------------------
# 调拨单
# ---------------------------------------------------------------------------

@transaction.atomic
def create_movement(*, doc_date, from_warehouse, to_warehouse, lines, operator=None,
                    description=''):
    if from_warehouse.pk == to_warehouse.pk:
        # 同仓调拨仍允许，用于库位间转移
        pass
    if not lines:
        raise ValueError('调拨单至少需要一行明细')
    doc = Movement.objects.create(
        doc_no=next_number('movement'), doc_date=doc_date,
        from_warehouse=from_warehouse, to_warehouse=to_warehouse,
        description=description, created_by=operator, **_scope(Movement, operator),
    )
    for index, row in enumerate(lines, start=1):
        sku = row['sku']
        quantity = row.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('调拨数量必须为正整数')
        MovementLine.objects.create(
            movement=doc, line_no=index, sku=sku, quantity=quantity,
            from_locator=_get_locator(from_warehouse, row.get('from_locator_id')),
            to_locator=_get_locator(to_warehouse, row.get('to_locator_id')),
            lot=_get_lot(sku, row.get('lot_id')),
            attribute_instance=row.get('attribute_instance'),
            unit_cost=row.get('unit_cost'),
        )
    return doc


def validate_movement(doc):
    if not doc.lines.exists():
        raise ValueError('调拨单至少需要一行明细')
    for line in doc.lines.select_related('sku__product'):
        if line.quantity <= 0:
            raise ValueError(f'第 {line.line_no} 行数量必须大于 0')


def _apply_movement_line(doc, line, quantity, operator=None):
    if quantity <= 0:
        return None
    unit_cost = line.unit_cost
    if unit_cost is None:
        unit_cost = costing.current_unit_cost(doc.from_warehouse, line.sku, line.lot)
    out_movement = record_movement(
        sku=line.sku, warehouse=doc.from_warehouse, biz_type='transfer_out',
        quantity=-quantity, biz_ref=doc.doc_no, unit_cost=unit_cost,
        operator=operator, remark=f'调拨出 {doc.doc_no}',
        locator=line.from_locator, lot=line.lot,
        attribute_instance=line.attribute_instance,
    )
    record_movement(
        sku=line.sku, warehouse=doc.to_warehouse, biz_type='transfer_in',
        quantity=quantity, biz_ref=doc.doc_no, unit_cost=out_movement.unit_cost,
        operator=operator, remark=f'调拨入 {doc.doc_no}',
        locator=line.to_locator, lot=line.lot,
        attribute_instance=line.attribute_instance,
    )
    line.confirmed_quantity += quantity
    fields = ['confirmed_quantity']
    if line.unit_cost is None and out_movement.unit_cost is not None:
        line.unit_cost = out_movement.unit_cost
        fields.append('unit_cost')
    line.save(update_fields=fields)
    return out_movement


def apply_movement(doc, operator=None):
    doc = Movement.objects.select_for_update().get(pk=doc.pk)
    for line in doc.lines.select_related('sku__product', 'lot').order_by('line_no', 'id'):
        remaining = line.remaining_quantity
        if remaining > 0:
            _apply_movement_line(doc, line, remaining, operator=operator)
    doc.completed_at = doc.completed_at or timezone.now()
    doc.save(update_fields=['completed_at', 'updated_at'])
    return doc


def reverse_movement_stock(doc, operator=None, reason=''):
    doc = Movement.objects.select_for_update().get(pk=doc.pk)
    if doc.completed_at is None:
        return []
    movements = []
    for line in doc.lines.select_related('sku__product', 'lot').order_by('line_no', 'id'):
        if line.confirmed_quantity <= 0:
            continue
        movements.append(record_movement(
            sku=line.sku, warehouse=doc.to_warehouse, biz_type='reverse',
            quantity=-line.confirmed_quantity, biz_ref=doc.doc_no, unit_cost=line.unit_cost,
            operator=operator, remark=f'{reason}反向调拨入 {doc.doc_no}',
            locator=line.to_locator, lot=line.lot,
            attribute_instance=line.attribute_instance,
        ))
        movements.append(record_movement(
            sku=line.sku, warehouse=doc.from_warehouse, biz_type='reverse',
            quantity=line.confirmed_quantity, biz_ref=doc.doc_no, unit_cost=line.unit_cost,
            operator=operator, remark=f'{reason}反向调拨出 {doc.doc_no}',
            locator=line.from_locator, lot=line.lot,
            attribute_instance=line.attribute_instance,
        ))
        line.confirmed_quantity = 0
        line.save(update_fields=['confirmed_quantity'])
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    from .posting import reverse_posting

    reverse_posting(doc)
    return movements


@transaction.atomic
def create_movement_confirm(*, movement, doc_date, lines, operator=None, description=''):
    if movement.doc_status in ('VO', 'RE'):
        raise ValueError('已作废/冲销的调拨单不能确认')
    if not lines:
        raise ValueError('确认单至少需要一行明细')
    doc = MovementConfirm.objects.create(
        doc_no=next_number('movement_confirm'), movement=movement, doc_date=doc_date,
        description=description, created_by=operator, **_scope(MovementConfirm, operator),
    )
    for row in lines:
        line = movement.lines.filter(pk=row['movement_line_id']).first()
        if line is None:
            raise ValueError(f'确认行不属于该调拨单：{row.get("movement_line_id")}')
        quantity = row.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('确认数量必须为正整数')
        MovementConfirmLine.objects.create(
            movement_confirm=doc, movement_line=line, quantity=quantity,
        )
    return doc


def validate_movement_confirm(doc):
    if not doc.lines.exists():
        raise ValueError('确认单至少需要一行明细')
    for line in doc.lines.select_related('movement_line'):
        if line.quantity > line.movement_line.remaining_quantity:
            raise ValueError(
                f'确认数量超出未确认数（行 {line.movement_line.line_no}：'
                f'未确认 {line.movement_line.remaining_quantity}，本次 {line.quantity}）'
            )


def apply_movement_confirm(doc, operator=None):
    doc = MovementConfirm.objects.select_for_update().get(pk=doc.pk)
    for line in doc.lines.select_related('movement_line__sku__product', 'movement_line__lot').order_by('id'):
        _apply_movement_line(doc.movement, line.movement_line, line.quantity, operator=operator)
    doc.completed_at = timezone.now()
    doc.save(update_fields=['completed_at', 'updated_at'])
    if not doc.movement.lines.filter(confirmed_quantity__lt=F('quantity')).exists():
        doc.movement.completed_at = doc.movement.completed_at or timezone.now()
        doc.movement.save(update_fields=['completed_at', 'updated_at'])
    return doc


def reverse_movement_confirm(doc, operator=None, reason=''):
    doc = MovementConfirm.objects.select_for_update().get(pk=doc.pk)
    if doc.completed_at is None:
        return []
    movement = doc.movement
    movements = []
    for line in doc.lines.select_related('movement_line__sku__product', 'movement_line__lot').order_by('id'):
        ml = line.movement_line
        movements.append(record_movement(
            sku=ml.sku, warehouse=movement.to_warehouse, biz_type='reverse',
            quantity=-line.quantity, biz_ref=doc.doc_no, unit_cost=ml.unit_cost,
            operator=operator, remark=f'{reason}反向确认调入 {doc.doc_no}',
            locator=ml.to_locator, lot=ml.lot,
            attribute_instance=ml.attribute_instance,
        ))
        movements.append(record_movement(
            sku=ml.sku, warehouse=movement.from_warehouse, biz_type='reverse',
            quantity=line.quantity, biz_ref=doc.doc_no, unit_cost=ml.unit_cost,
            operator=operator, remark=f'{reason}反向确认调出 {doc.doc_no}',
            locator=ml.from_locator, lot=ml.lot,
            attribute_instance=ml.attribute_instance,
        ))
        ml.confirmed_quantity = max(ml.confirmed_quantity - line.quantity, 0)
        ml.save(update_fields=['confirmed_quantity'])
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    return movements


# ---------------------------------------------------------------------------
# 追溯查询（M2-4）
# ---------------------------------------------------------------------------

def trace_lot(lot):
    """批次正反向追溯：批次全部出入库流水 + 关联单据。"""
    movements = StockMovement.objects.filter(lot=lot).select_related(
        'warehouse', 'sku', 'locator').order_by('created_at', 'id')
    biz_refs = sorted({mv.biz_ref for mv in movements if mv.biz_ref})
    return {
        'lot': {
            'id': lot.id, 'code': lot.code, 'sku_id': lot.sku_id,
            'sku_code': lot.sku.code, 'status': lot.status,
        },
        'movements': movements,
        'biz_refs': biz_refs,
        'documents': {
            'inout': list(InOut.objects.filter(doc_no__in=biz_refs).values(
                'id', 'doc_no', 'io_type', 'doc_date', 'doc_status')),
            'movement': list(Movement.objects.filter(doc_no__in=biz_refs).values(
                'id', 'doc_no', 'doc_date', 'doc_status')),
            'inventory': list(Inventory.objects.filter(doc_no__in=biz_refs).values(
                'id', 'doc_no', 'doc_date', 'doc_status')),
        },
    }


def trace_serial(serial_no):
    """序列号追溯：按序列号查全部库存流水。"""
    return StockMovement.objects.filter(
        serial_no__contains=serial_no,
    ).select_related('warehouse', 'sku', 'lot', 'locator').order_by('created_at', 'id')


def trace_document(doc):
    """单据 → 批次/序列号（正向）：返回行级维度与流水。"""
    movements = StockMovement.objects.filter(biz_ref=doc.doc_no).select_related(
        'sku', 'lot', 'locator', 'warehouse').order_by('created_at', 'id')
    return {
        'doc_no': doc.doc_no,
        'movements': movements,
        'lots': [
            {'id': lot.id, 'code': lot.code, 'sku_id': lot.sku_id}
            for lot in Lot.objects.filter(pk__in=movements.values('lot_id'))
        ],
        'serials': sorted({
            code.strip()
            for mv in movements for code in (mv.serial_no or '').split(',') if code.strip()
        }),
    }


# ---------------------------------------------------------------------------
# 补货（M2-5）
# ---------------------------------------------------------------------------

def compute_in_transit(warehouse, sku):
    """在途 = 该仓该 SKU 的采购未收数量（已确认/部分收货的采购单）。"""
    from purchase.models import PurchaseOrder, PurchaseOrderItem

    agg = PurchaseOrderItem.objects.filter(
        order__warehouse=warehouse, sku=sku,
        order__status__in=[PurchaseOrder.Status.CONFIRMED, PurchaseOrder.Status.PARTIAL_RECEIVED],
    ).values('quantity', 'received_quantity')
    return sum(max(row['quantity'] - row['received_quantity'], 0) for row in agg)


@transaction.atomic
def run_replenish(warehouse=None):
    """按补货规则计算净需求，生成/刷新待处理补货建议。"""
    from .models import Replenish, ReplenishSuggestion

    rules = Replenish.objects.filter(is_active=True)
    if warehouse is not None:
        rules = rules.filter(warehouse=warehouse)
    suggestions = []
    for rule in rules.select_related('warehouse', 'sku'):
        on_hand, _locked = stock_summary(rule.sku, rule.warehouse)
        in_transit = compute_in_transit(rule.warehouse, rule.sku)
        trigger = rule.reorder_point or rule.min_qty
        projected = on_hand + in_transit - rule.safety_qty
        if projected > trigger:
            continue
        target = rule.max_qty or rule.min_qty
        suggested = max(target - projected, 0)
        if suggested <= 0:
            continue
        suggestion, _created = ReplenishSuggestion.objects.update_or_create(
            warehouse=rule.warehouse, sku=rule.sku, status=ReplenishSuggestion.Status.OPEN,
            defaults={
                'on_hand': on_hand, 'in_transit': in_transit,
                'safety_qty': rule.safety_qty, 'suggested_qty': suggested,
                'note': f'补货点 {trigger} / 上限 {target}',
            },
        )
        suggestions.append(suggestion)
    return suggestions
