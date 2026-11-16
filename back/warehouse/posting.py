"""M2-6 库存单据过账适配器：出入库/盘点/调拨 complete 时生成库存与成本分录。

科目按仓覆盖（WarehouseAcct）优先，缺失回退账套默认科目（SchemaDefaultAccount）。
采购收货按 GRIR 暂估（借 库存 / 贷 应付暂估），销售出库结转 COGS（借 成本 / 贷 库存），
盘盈盘亏走待处理财产损溢；调拨仅仓间转移库存科目。
"""
from decimal import Decimal

from django.db.models import Q

from accounting.engine import Entry, post_external_fact, reverse_external_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import AccountingError, default_schema, resolve_account
from common_doc.doc_status import Posted

from . import costing
from .models import WarehouseAcct

# 库存单据业务 → (借方科目键, 贷方科目键)
INOUT_KEYS = {
    'purchase_receipt': (SchemaDefaultAccount.Key.INVENTORY, SchemaDefaultAccount.Key.GRIR),
    'sales_issue': (SchemaDefaultAccount.Key.COGS, SchemaDefaultAccount.Key.INVENTORY),
    'customer_return': (SchemaDefaultAccount.Key.INVENTORY, SchemaDefaultAccount.Key.COGS),
    'supplier_return': (SchemaDefaultAccount.Key.GRIR, SchemaDefaultAccount.Key.INVENTORY),
    'other_receipt': (
        SchemaDefaultAccount.Key.INVENTORY, SchemaDefaultAccount.Key.INVENTORY_ADJUSTMENT,
    ),
    'other_issue': (
        SchemaDefaultAccount.Key.INVENTORY_ADJUSTMENT, SchemaDefaultAccount.Key.INVENTORY,
    ),
}


def _account(schema, warehouse, key):
    mapping = WarehouseAcct.objects.filter(
        warehouse=warehouse, key=key,
    ).filter(Q(schema=schema) | Q(schema__isnull=True)).select_related('account').first()
    if mapping is not None:
        return mapping.account
    return resolve_account(schema, key)


def _line_cost(doc, line):
    if line.unit_cost is not None:
        return Decimal(line.unit_cost)
    warehouse = getattr(doc, 'warehouse', None)
    if warehouse is not None:
        return costing.current_unit_cost(warehouse, line.sku, getattr(line, 'lot', None))
    return Decimal(getattr(line.sku, 'cost', 0) or 0)


def _post(doc, entries, description):
    if not entries:
        doc.posted = Posted.POSTED
        doc.posting_note = '金额为 0，无需过账'
        doc.save(update_fields=['posted', 'posting_note'])
        return None
    schema = default_schema()
    fact = post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.doc_no,
        schema=schema, currency=schema.currency, conversion_rate=1,
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=description,
    )
    doc.posted = Posted.POSTED
    doc.posting_note = ''
    doc.save(update_fields=['posted', 'posting_note'])
    return fact


def post_inout(doc):
    schema = default_schema()
    debit_key, credit_key = INOUT_KEYS[doc.io_type]
    debit_account = _account(schema, doc.warehouse, debit_key)
    credit_account = _account(schema, doc.warehouse, credit_key)
    entries = []
    total = Decimal('0')
    for line in doc.lines.select_related('sku', 'lot').order_by('line_no', 'id'):
        amount = (Decimal(line.confirmed_quantity or line.quantity) * _line_cost(doc, line))
        amount = amount.quantize(Decimal('0.01'))
        if amount <= 0:
            continue
        total += amount
        entries.append(Entry(
            account=debit_account, debit=amount,
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, quantity=line.quantity,
            source_line_id=line.pk, org=doc.org,
        ))
        entries.append(Entry(
            account=credit_account, credit=amount,
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, quantity=line.quantity,
            source_line_id=line.pk, org=doc.org,
        ))
    return _post(doc, entries, f'{doc.get_io_type_display()} {doc.doc_no}')


def post_inventory(doc):
    schema = default_schema()
    inventory = _account(schema, doc.warehouse, SchemaDefaultAccount.Key.INVENTORY)
    adjustment = _account(
        schema, doc.warehouse, SchemaDefaultAccount.Key.INVENTORY_ADJUSTMENT)
    entries = []
    for line in doc.lines.select_related('sku', 'lot').order_by('line_no', 'id'):
        if not line.applied_quantity:
            continue
        amount = (Decimal(abs(line.applied_quantity)) * _line_cost(doc, line)).quantize(
            Decimal('0.01'))
        if amount <= 0:
            continue
        gain = line.applied_quantity > 0
        entries.append(Entry(
            account=inventory, debit=amount if gain else Decimal('0'),
            credit=Decimal('0') if gain else amount,
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, quantity=abs(line.applied_quantity),
            source_line_id=line.pk, org=doc.org,
        ))
        entries.append(Entry(
            account=adjustment, debit=Decimal('0') if gain else amount,
            credit=amount if gain else Decimal('0'),
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, source_line_id=line.pk, org=doc.org,
        ))
    return _post(doc, entries, f'盘点 {doc.doc_no}')


def post_movement(doc):
    schema = default_schema()
    entries = []
    for line in doc.lines.select_related('sku', 'lot').order_by('line_no', 'id'):
        quantity = line.confirmed_quantity or line.quantity
        amount = (Decimal(quantity) * _line_cost(doc, line)).quantize(Decimal('0.01'))
        if amount <= 0:
            continue
        out_account = _account(schema, doc.from_warehouse, SchemaDefaultAccount.Key.INVENTORY)
        in_account = _account(schema, doc.to_warehouse, SchemaDefaultAccount.Key.INVENTORY)
        entries.append(Entry(
            account=in_account, debit=amount,
            description=f'{doc.doc_no} 调入 {line.sku.code}',
            product=line.sku.product, quantity=quantity,
            source_line_id=line.pk, org=doc.org,
        ))
        entries.append(Entry(
            account=out_account, credit=amount,
            description=f'{doc.doc_no} 调出 {line.sku.code}',
            product=line.sku.product, quantity=quantity,
            source_line_id=line.pk, org=doc.org,
        ))
    return _post(doc, entries, f'调拨 {doc.doc_no}')


def reverse_posting(doc):
    """作废/冲销库存单据时红冲已生成分录（未过账或缺分录时静默跳过）。"""
    if doc.posted != Posted.POSTED:
        return None
    try:
        return reverse_external_fact(
            doc_type=doc.doc_type, doc_id=doc.pk, description=f'冲销 {doc.doc_no}',
        )
    except AccountingError:
        return None


class InOutPostingAdapter:
    def post(self, doc):
        post_inout(doc)


class InventoryPostingAdapter:
    def post(self, doc):
        post_inventory(doc)


class MovementPostingAdapter:
    def post(self, doc):
        post_movement(doc)
