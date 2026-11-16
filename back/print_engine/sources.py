"""单据 → 打印上下文（M4-5）。

打印层不绑定具体业务模型：`build_context(doc_type, obj)` 把单据转换成
「表头键值 + 明细行」的扁平字典，模板字段用点路径取值。新增单据类型只需
在 `SOURCES` 注册模型并补一个 `_ctx_*` 转换函数。
"""
from decimal import Decimal, InvalidOperation

from django.apps import apps


SOURCES = {
    'sales_invoice': ('accounting', 'Invoice'),
    'purchase_order': ('purchase', 'PurchaseOrder'),
    'delivery_note': ('warehouse', 'InOut'),
    'stock_count': ('warehouse', 'Inventory'),
    'payment_voucher': ('finance', 'Payment'),
    'dunning_letter': ('finance', 'DunningRun'),
    'pos_receipt': ('sales', 'PosOrder'),
}


def load_document(doc_type, object_id):
    """按 doc_type 取单据；未知类型或不存在返回 None。"""
    entry = SOURCES.get(doc_type)
    if entry is None:
        return None
    model = apps.get_model(*entry)
    return model.objects.filter(pk=object_id).first()


def _money(value):
    try:
        return f'{Decimal(str(value)):,.2f}'
    except (InvalidOperation, TypeError, ValueError):
        return ''


def _text(value):
    if value is None:
        return ''
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m-%d')
    return str(value)


def _sku_label(sku):
    if sku is None:
        return ''
    product = getattr(sku, 'product', None)
    name = getattr(product, 'title', '') or getattr(product, 'name', '') or ''
    code = getattr(sku, 'code', '') or ''
    return f'{name}（{code}）' if name and code else (name or code or str(sku))


def _base(obj, **extra):
    if hasattr(obj, 'get_doc_status_display'):
        status = obj.get_doc_status_display()
    elif hasattr(obj, 'get_status_display'):
        status = obj.get_status_display()
    else:
        status = ''
    ctx = {
        'doc_no': _text(getattr(obj, 'doc_no', '') or getattr(obj, 'code', '')),
        'status': _text(status),
        'note': _text(getattr(obj, 'note', '') or getattr(obj, 'description', '')),
        'created_at': _text(getattr(obj, 'created_at', '')),
        'lines': [],
    }
    ctx.update({k: _text(v) for k, v in extra.items()})
    return ctx


def _ctx_sales_invoice(obj):
    ctx = _base(
        obj,
        doc_date=obj.doc_date,
        partner=obj.partner.name if obj.partner else '',
        direction=obj.get_direction_display(),
        currency=getattr(obj.currency, 'code', '') if obj.currency else '',
        total_amount=_money(obj.total_amount),
        tax_amount=_money(obj.tax_amount),
    )
    ctx['lines'] = [
        {
            'line_no': line.line_no,
            'item': line.description or (line.product.name if line.product else ''),
            'spec': getattr(line.sku, 'code', '') if line.sku else '',
            'quantity': _text(line.quantity),
            'unit_price': _money(line.unit_price),
            'amount': _money(line.amount),
        }
        for line in obj.lines.all()
    ]
    return ctx


def _ctx_purchase_order(obj):
    ctx = _base(
        obj,
        doc_date=obj.order_date,
        partner=obj.partner.name if obj.partner else '',
        warehouse=obj.warehouse.name if obj.warehouse else '',
        total_amount=_money(obj.total_amount),
    )
    ctx['lines'] = [
        {
            'line_no': index,
            'item': _sku_label(item.sku),
            'spec': getattr(item.uom, 'code', '') if item.uom else '',
            'quantity': _text(item.quantity),
            'unit_price': _money(item.unit_price),
            'amount': _money(item.amount),
        }
        for index, item in enumerate(obj.items.all(), start=1)
    ]
    return ctx


def _ctx_delivery_note(obj):
    ctx = _base(
        obj,
        doc_date=obj.doc_date,
        partner=obj.partner.name if obj.partner else '',
        warehouse=obj.warehouse.name if obj.warehouse else '',
        io_type=obj.get_io_type_display(),
        source_doc=obj.source_doc,
    )
    ctx['lines'] = [
        {
            'line_no': line.line_no,
            'item': _sku_label(line.sku),
            'spec': getattr(line.lot, 'code', '') if line.lot else '',
            'quantity': _text(line.quantity),
            'unit_price': _money(line.unit_cost) if line.unit_cost is not None else '',
            'amount': _money(Decimal(line.quantity) * line.unit_cost)
            if line.unit_cost is not None else '',
        }
        for line in obj.lines.all()
    ]
    return ctx


def _ctx_stock_count(obj):
    ctx = _base(
        obj,
        doc_date=obj.doc_date,
        warehouse=obj.warehouse.name if obj.warehouse else '',
    )
    ctx['lines'] = [
        {
            'line_no': line.line_no,
            'item': _sku_label(line.sku),
            'spec': getattr(line.locator, 'code', '') if line.locator else '',
            'quantity': _text(line.counted_quantity),
            'unit_price': _money(line.unit_cost) if line.unit_cost is not None else '',
            'amount': _text(line.difference),
        }
        for line in obj.lines.all()
    ]
    return ctx


def _ctx_payment_voucher(obj):
    return _base(
        obj,
        doc_date=obj.doc_date,
        partner=obj.partner.name if obj.partner else '',
        direction=obj.get_direction_display(),
        amount=_money(obj.amount),
        method=obj.get_method_display(),
        reference=obj.reference,
    )


def _ctx_dunning_letter(obj):
    ctx = _base(
        obj,
        doc_date=obj.run_date,
        as_of_date=obj.as_of_date,
        amount=_money(obj.total_amount),
        fee=_money(obj.total_fee),
        interest=_money(obj.total_interest),
        line_count=obj.line_count,
        level=obj.dunning.name if obj.dunning else '',
    )
    ctx['lines'] = [
        {
            'line_no': index,
            'item': line.partner_name,
            'spec': line.doc_no,
            'quantity': _text(line.days_overdue),
            'unit_price': _money(line.open_amount),
            'amount': _money(line.fee + line.interest),
        }
        for index, line in enumerate(obj.lines.all(), start=1)
    ]
    return ctx


def _ctx_pos_receipt(obj):
    ctx = _base(
        obj,
        doc_date=obj.doc_date,
        partner=obj.customer.name if obj.customer else '',
        amount=_money(getattr(obj, 'total_amount', obj.subtotal)),
        subtotal=_money(obj.subtotal),
        discount=_money(obj.discount_amount),
        tax=_money(obj.tax_amount),
    )
    ctx['lines'] = [
        {
            'line_no': index,
            'item': _sku_label(line.sku) if getattr(line, 'sku', None) else _text(getattr(line, 'name', '')),
            'spec': getattr(line, 'spec', ''),
            'quantity': _text(line.quantity),
            'unit_price': _money(line.unit_price),
            'amount': _money(line.amount),
        }
        for index, line in enumerate(obj.lines.all(), start=1)
    ]
    return ctx


_BUILDERS = {
    'sales_invoice': _ctx_sales_invoice,
    'purchase_order': _ctx_purchase_order,
    'delivery_note': _ctx_delivery_note,
    'stock_count': _ctx_stock_count,
    'payment_voucher': _ctx_payment_voucher,
    'dunning_letter': _ctx_dunning_letter,
    'pos_receipt': _ctx_pos_receipt,
}


def build_context(doc_type, obj):
    builder = _BUILDERS.get(doc_type)
    if builder is not None:
        return builder(obj)
    return _base(obj, amount='')


def resolve_field(ctx, path):
    """点路径取值：先查顶层，再查 lines[0] 之外的同名字段。"""
    if not path:
        return ''
    value = ctx
    for part in path.split('.'):
        if isinstance(value, dict):
            value = value.get(part, '')
        else:
            value = getattr(value, part, '')
    return _text(value)
