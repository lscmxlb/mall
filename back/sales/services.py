"""M3-4 通用 B2B 销售链服务层。

报价单：创建/发出/接受/转订单/取消/删除；销售订单：创建/编辑/确认/出库/开票/关闭/取消/删除。
出库经 `warehouse.services_docs.create_inout` 落 `InOut(sales_issue)`，开票复用
`accounting.Invoice`（direction=sales），过账时自动生成应收与税/付款计划。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone

from accounting.models import Invoice, InvoiceLine
from accounting.services import default_schema
from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.models import Currency
from common_doc.uom import convert_to_base, product_base_uom
from core.services import next_number
from pricing.services import PricingError, resolve_price
from roles.data_scope import scope_kwargs
from warehouse.models import InOut, Warehouse
from warehouse.services_docs import create_inout

from .models import (
    QTY, InvoiceSchedule, Quotation, QuotationLine, SalesOrder, SalesOrderItem,
    SalesOrderLog,
)

CUSTOMER_TYPES = ('customer', 'both')
MATCHED_STATUSES = (DocStatus.COMPLETED, DocStatus.CLOSED)
MONEY = Decimal('0.01')
PRICE = Decimal('0.000001')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _qty(value):
    return Decimal(value).quantize(QTY, rounding=ROUND_HALF_UP)


def _price(value):
    return Decimal(value).quantize(PRICE, rounding=ROUND_HALF_UP)


def _default_warehouse():
    return Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()


def _default_currency():
    currency = Currency.objects.filter(is_base=True).first()
    if currency is None:
        currency = Currency.objects.filter(is_active=True).order_by('id').first()
    if currency is None:
        raise ValueError('未配置币种，请先维护币种主数据')
    return currency


def _validate_partner(partner):
    if partner is None:
        raise ValueError('客户不能为空')
    if partner.type not in CUSTOMER_TYPES:
        raise ValueError('所选往来单位不是客户/既供又客类型')
    if not partner.is_active:
        raise ValueError('客户已停用，不能用于销售')


def _log(order, action, description='', operator=None):
    return SalesOrderLog.objects.create(
        order=order, user=operator, action=action, description=description,
    )


def _normalize_lines(lines, *, partner, on_date, currency):
    """校验并归一化明细：UOM 折算基本单位；未给单价时按价目表取价。"""
    if not lines:
        raise ValueError('至少需要一条明细')
    seen = set()
    normalized = []
    for row in lines:
        sku = row.get('sku')
        if sku is None:
            raise ValueError('明细必须指定 SKU')
        if sku.id in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.id)

        uom = row.get('uom')
        qty_entered = row.get('qty_entered')
        if uom is not None and qty_entered is not None:
            qty_entered = _qty(qty_entered)
            if qty_entered <= 0:
                raise ValueError('销售数量必须大于 0')
            try:
                quantity = _qty(convert_to_base(qty_entered, uom, sku.product))
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
        else:
            raw_quantity = row.get('quantity')
            if raw_quantity is None:
                raise ValueError('明细必须提供 quantity（基本单位）或 uom + qty_entered')
            quantity = _qty(raw_quantity)
            if quantity <= 0:
                raise ValueError('销售数量必须大于 0')
            uom = product_base_uom(sku.product)
            qty_entered = quantity

        unit_price = row.get('unit_price')
        discount_percent = row.get('discount_percent')
        if unit_price is None:
            try:
                resolved = resolve_price(
                    sku, qty=quantity, partner=partner, on_date=on_date,
                    currency=currency, uom=uom,
                )
            except PricingError as exc:
                raise ValueError(str(exc)) from exc
            # 基础价 + 折扣率分开落库，避免把已折扣的 final_price 再打折一次
            unit_price = resolved['base_price']
            if discount_percent is None:
                discount_percent = resolved['discount_percent']
        unit_price = _price(unit_price)
        if unit_price < 0:
            raise ValueError('销售单价不能为负')
        discount_percent = Decimal(discount_percent or 0)
        if discount_percent < 0 or discount_percent > 100:
            raise ValueError('折扣率必须在 0~100 之间')
        tax_rate = Decimal(row.get('tax_rate') or 0)
        if tax_rate < 0 or tax_rate >= 1:
            raise ValueError('税率必须在 [0, 1) 之间')

        normalized.append({
            'sku': sku, 'quantity': quantity, 'uom': uom,
            'qty_entered': _qty(qty_entered), 'qty_converted': _qty(quantity),
            'unit_price': unit_price, 'discount_percent': discount_percent,
            'tax_rate': tax_rate, 'description': row.get('description', '') or '',
        })
    return normalized


def _line_total(item):
    gross = (item['quantity'] * item['unit_price']).quantize(MONEY, rounding=ROUND_HALF_UP)
    net = gross * (Decimal('1') - item['discount_percent'] / Decimal('100'))
    return net.quantize(MONEY, rounding=ROUND_HALF_UP)


def _order_total(items):
    return sum((_line_total(item) for item in items), Decimal('0'))


# ---------------------------------------------------------------------------
# 报价单
# ---------------------------------------------------------------------------

@transaction.atomic
def create_quotation(*, partner, lines, operator=None, doc_date=None, valid_until=None,
                     currency=None, payment_term=None, price_list=None,
                     salesperson=None, warehouse=None, note=''):
    _validate_partner(partner)
    doc_date = doc_date or timezone.localdate()
    currency = currency or _default_currency()
    items = _normalize_lines(lines, partner=partner, on_date=doc_date, currency=currency)

    quotation = Quotation.objects.create(
        code=next_number('quotation'),
        partner=partner,
        doc_date=doc_date,
        valid_until=valid_until,
        currency=currency,
        conversion_rate=Decimal('1'),
        price_list=price_list,
        payment_term=payment_term,
        salesperson=salesperson,
        warehouse=warehouse,
        note=note or '',
        created_by=operator,
        **scope_kwargs(Quotation, operator),
    )
    for index, item in enumerate(items, start=1):
        QuotationLine.objects.create(
            quotation=quotation, line_no=index, sku=item['sku'],
            quantity=item['quantity'], uom=item['uom'],
            qty_entered=item['qty_entered'], qty_converted=item['qty_converted'],
            unit_price=item['unit_price'], discount_percent=item['discount_percent'],
            tax_rate=item['tax_rate'], description=item['description'],
        )
    quotation.total_amount = _order_total(items)
    quotation.save(update_fields=['total_amount', 'updated_at'])
    return quotation


@transaction.atomic
def update_quotation(quotation, *, partner=None, lines=None, doc_date=None,
                     valid_until=None, currency=None, payment_term=None,
                     price_list=None, salesperson=None, warehouse=None, note=None):
    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Quotation.Status.DRAFT:
        raise ValueError('仅草稿状态的报价单可以编辑')
    if partner is not None:
        _validate_partner(partner)
        quotation.partner = partner
    if doc_date is not None:
        quotation.doc_date = doc_date
    if valid_until is not None:
        quotation.valid_until = valid_until
    if currency is not None:
        quotation.currency = currency
    for field, value in (
        ('payment_term', payment_term), ('price_list', price_list),
        ('salesperson', salesperson), ('warehouse', warehouse),
    ):
        if value is not None:
            setattr(quotation, field, value)
    if note is not None:
        quotation.note = note

    if lines is not None:
        items = _normalize_lines(
            lines, partner=quotation.partner, on_date=quotation.doc_date,
            currency=quotation.currency,
        )
        quotation.lines.all().delete()
        for index, item in enumerate(items, start=1):
            QuotationLine.objects.create(
                quotation=quotation, line_no=index, sku=item['sku'],
                quantity=item['quantity'], uom=item['uom'],
                qty_entered=item['qty_entered'], qty_converted=item['qty_converted'],
                unit_price=item['unit_price'], discount_percent=item['discount_percent'],
                tax_rate=item['tax_rate'], description=item['description'],
            )
        quotation.total_amount = _order_total(items)
    quotation.save()
    return quotation


@transaction.atomic
def _approval_ctx(doc, related):
    """审批条件上下文：金额/客户/最大行折扣率（discount_gte 策略用）。"""
    discount = related.aggregate(peak=Max('discount_percent'))['peak']
    return {
        'amount': str(doc.total_amount),
        'partner_id': doc.partner_id,
        'discount_percent': str(discount or 0),
    }


@transaction.atomic
def send_quotation(quotation, operator=None):
    """发出报价：命中审批策略时保持草稿待审（workflow 回调通过后再发出）。"""
    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Quotation.Status.DRAFT:
        raise ValueError(f'当前状态（{quotation.get_status_display()}）不能发出')
    if not quotation.lines.exists():
        raise ValueError('报价单至少需要一条明细')

    from workflow.services import request_approval

    record = request_approval(
        'quotation', quotation, operator=operator, ctx=_approval_ctx(quotation, quotation.lines),
    )
    if record is not None and record.status == 'pending':
        return quotation
    return _do_send(quotation, operator)


def _do_send(quotation, operator=None):
    """执行发出落态（免审直通 / 审批通过回调共用入口，幂等）。"""
    if quotation.status != Quotation.Status.DRAFT:
        return quotation
    quotation.status = Quotation.Status.SENT
    quotation.save(update_fields=['status', 'updated_at'])
    return quotation


def _on_quotation_approval(action, record, operator):
    """审批结果回调：通过 → 报价发出；驳回 → 保持草稿，可修改后重新提交。"""
    quotation = Quotation.objects.filter(pk=record.object_id).first()
    if quotation is None:
        return
    if action == 'approved':
        _do_send(quotation, operator)


@transaction.atomic
def accept_quotation(quotation, operator=None):
    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Quotation.Status.SENT:
        raise ValueError(f'当前状态（{quotation.get_status_display()}）不能接受')
    quotation.status = Quotation.Status.ACCEPTED
    quotation.accepted_at = timezone.now()
    quotation.save(update_fields=['status', 'accepted_at', 'updated_at'])
    return quotation


@transaction.atomic
def convert_quotation_to_order(quotation, *, operator=None, warehouse=None,
                               order_date=None, note=''):
    """已接受报价转销售订单（草稿），源类型固定 quotation。"""
    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Quotation.Status.ACCEPTED:
        raise ValueError(f'当前状态（{quotation.get_status_display()}）不能转销售订单')
    if quotation.converted_order_id:
        raise ValueError('该报价单已转过销售订单')
    lines = [
        {
            'sku': line.sku, 'quantity': line.quantity, 'uom': line.uom,
            'qty_entered': line.qty_entered, 'unit_price': line.unit_price,
            'discount_percent': line.discount_percent, 'tax_rate': line.tax_rate,
            'description': line.description,
        }
        for line in quotation.lines.select_related('sku__product')
    ]
    order = create_order(
        partner=quotation.partner,
        lines=lines,
        operator=operator,
        warehouse=warehouse or quotation.warehouse,
        order_date=order_date or timezone.localdate(),
        currency=quotation.currency,
        price_list=quotation.price_list,
        payment_term=quotation.payment_term,
        salesperson=quotation.salesperson,
        note=note or f'由报价单 {quotation.code} 转入',
        source_type=SalesOrder.SourceType.QUOTATION,
    )
    quotation.converted_order = order
    quotation.status = Quotation.Status.CONVERTED
    quotation.save(update_fields=['converted_order', 'status', 'updated_at'])
    return order


@transaction.atomic
def cancel_quotation(quotation, operator=None, reason=''):
    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status not in (Quotation.Status.DRAFT, Quotation.Status.SENT):
        raise ValueError(f'当前状态（{quotation.get_status_display()}）不能取消')
    quotation.status = Quotation.Status.CANCELLED
    quotation.cancelled_at = timezone.now()
    quotation.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    from workflow.services import cancel_pending_approvals

    cancel_pending_approvals(quotation, operator=operator)
    return quotation


@transaction.atomic
def delete_quotation(quotation):
    from workflow.services import pending_approval_for, purge_approvals

    quotation = Quotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Quotation.Status.DRAFT:
        raise ValueError('仅草稿状态的报价单可以删除')
    if pending_approval_for(quotation) is not None:
        raise ValueError('待审批的报价单不能删除，请先取消')
    purge_approvals(quotation)
    quotation.delete()


# ---------------------------------------------------------------------------
# 销售订单
# ---------------------------------------------------------------------------

@transaction.atomic
def create_order(*, partner, lines, operator=None, warehouse=None, order_date=None,
                 delivery_date=None, currency=None, conversion_rate=Decimal('1'),
                 price_list=None, payment_term=None, salesperson=None, note='',
                 source_type=SalesOrder.SourceType.MANUAL):
    _validate_partner(partner)
    if source_type not in SalesOrder.SourceType.values:
        raise ValueError('来源类型不正确')
    order_date = order_date or timezone.localdate()
    currency = currency or _default_currency()
    items = _normalize_lines(lines, partner=partner, on_date=order_date, currency=currency)
    warehouse = warehouse or _default_warehouse()
    if warehouse is None:
        raise ValueError('没有可用仓库，请先创建仓库')

    order = SalesOrder.objects.create(
        code=next_number('sales_order'),
        partner=partner,
        warehouse=warehouse,
        order_date=order_date,
        delivery_date=delivery_date,
        currency=currency,
        conversion_rate=conversion_rate or 1,
        price_list=price_list,
        payment_term=payment_term,
        salesperson=salesperson,
        source_type=source_type,
        note=note or '',
        created_by=operator,
        **scope_kwargs(SalesOrder, operator),
    )
    for index, item in enumerate(items, start=1):
        SalesOrderItem.objects.create(
            order=order, line_no=index, sku=item['sku'],
            quantity=item['quantity'], uom=item['uom'],
            qty_entered=item['qty_entered'], qty_converted=item['qty_converted'],
            unit_price=item['unit_price'], discount_percent=item['discount_percent'],
            tax_rate=item['tax_rate'], description=item['description'],
        )
    order.total_amount = _order_total(items)
    order.save(update_fields=['total_amount', 'updated_at'])
    _log(order, 'created', f'创建销售订单 {order.code}，金额 {order.total_amount}', operator)
    return order


@transaction.atomic
def update_order(order, *, operator=None, partner=None, lines=None, warehouse=None,
                 order_date=None, delivery_date=None, currency=None,
                 conversion_rate=None, price_list=None, payment_term=None,
                 salesperson=None, note=None):
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != SalesOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的销售订单可以编辑')
    if partner is not None:
        _validate_partner(partner)
        order.partner = partner
    if warehouse is not None:
        order.warehouse = warehouse
    if order_date is not None:
        order.order_date = order_date
    if delivery_date is not None:
        order.delivery_date = delivery_date
    if currency is not None:
        order.currency = currency
    if conversion_rate is not None:
        order.conversion_rate = conversion_rate
    for field, value in (
        ('price_list', price_list), ('payment_term', payment_term),
        ('salesperson', salesperson),
    ):
        if value is not None:
            setattr(order, field, value)
    if note is not None:
        order.note = note

    if lines is not None:
        items = _normalize_lines(
            lines, partner=order.partner, on_date=order.order_date, currency=order.currency,
        )
        order.items.all().delete()
        for index, item in enumerate(items, start=1):
            SalesOrderItem.objects.create(
                order=order, line_no=index, sku=item['sku'],
                quantity=item['quantity'], uom=item['uom'],
                qty_entered=item['qty_entered'], qty_converted=item['qty_converted'],
                unit_price=item['unit_price'], discount_percent=item['discount_percent'],
                tax_rate=item['tax_rate'], description=item['description'],
            )
        order.total_amount = _order_total(items)
    order.save()
    _log(order, 'updated', f'编辑销售订单 {order.code}', operator)
    return order


@transaction.atomic
@transaction.atomic
def confirm_order(order, operator=None):
    """确认销售订单：命中审批策略时保持草稿待审（回调通过后再确认）。"""
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != SalesOrder.Status.DRAFT:
        raise ValueError(f'当前状态（{order.get_status_display()}）不能确认')
    if not order.items.exists():
        raise ValueError('销售订单至少需要一条明细')

    from workflow.services import request_approval

    record = request_approval(
        'sales_order', order, operator=operator, ctx=_approval_ctx(order, order.items),
    )
    if record is not None and record.status == 'pending':
        _log(order, 'approval_requested', f'触发审批策略「{record.flow.name}」，等待审批', operator)
        return order
    if record is not None:
        _log(order, 'approval_requested', f'审批流「{record.flow.name}」全自动节点直通', operator)
    return _do_confirm(order, operator)


def _do_confirm(order, operator=None):
    """执行确认落态（免审直通 / 审批通过回调共用入口，幂等）。"""
    if order.status != SalesOrder.Status.DRAFT:
        return order
    order.status = SalesOrder.Status.CONFIRMED
    order.confirmed_at = timezone.now()
    order.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    _log(order, 'confirmed', f'销售订单 {order.code} 已确认', operator)
    return order


def _on_sales_order_approval(action, record, operator):
    """审批结果回调：通过 → 订单确认；驳回 → 留痕保持草稿（可改后重新提交）。"""
    order = SalesOrder.objects.filter(pk=record.object_id).first()
    if order is None:
        return
    if action == 'approved':
        _do_confirm(order, operator)
    elif action == 'rejected':
        _log(order, 'approval_rejected', f'审批驳回（{record.flow.name}），销售订单保持草稿', operator)


def register_approval_handler():
    from workflow.services import register_handler

    register_handler('quotation', _on_quotation_approval)
    register_handler('sales_order', _on_sales_order_approval)


@transaction.atomic
def deliver_order(order, deliveries, operator=None, warehouse=None, doc_date=None):
    """销售出库：逐行累计出库并完成 InOut(sales_issue)，库存整数口径。

    deliveries: [{'item_id': int, 'quantity': Decimal|int}]，数量为基本单位。
    """
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status not in (SalesOrder.Status.CONFIRMED, SalesOrder.Status.PARTIAL_DELIVERED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能出库')
    if not deliveries:
        raise ValueError('请提供出库明细')

    items_by_id = {item.id: item for item in order.items.select_related('sku')}
    prepared = []
    inout_lines = []
    quantities = []
    for entry in deliveries:
        item = items_by_id.get(entry.get('item_id'))
        if item is None:
            raise ValueError(f'出库明细包含不属于本单的条目：{entry.get("item_id")}')
        quantity = Decimal(entry.get('quantity') or 0)
        if quantity <= 0:
            raise ValueError('出库数量必须大于 0')
        if quantity > item.undelivered_quantity:
            raise ValueError(
                f'{item.sku.code} 出库数量超出未出库数'
                f'（未出库 {item.undelivered_quantity}，本次 {quantity}）'
            )
        if quantity != quantity.to_integral_value():
            raise ValueError(
                f'{item.sku.code} 出库数量必须为整数基本单位（当前 {quantity}）'
            )
        prepared.append((item, quantity))
        inout_lines.append({
            'sku': item.sku, 'quantity': int(quantity),
            'description': f'销售订单 {order.code}',
        })
        quantities.append(f'{item.sku.code} x{quantity}')

    delivery = create_inout(
        io_type=InOut.Type.SALES_ISSUE,
        doc_date=doc_date or timezone.localdate(),
        warehouse=warehouse or order.warehouse,
        lines=inout_lines,
        operator=operator,
        partner=order.partner,
        source_doc=order.code,
        description=f'销售出库 {order.code}',
    )
    apply_action(delivery, DocAction.COMPLETE, operator=operator)

    for item, quantity in prepared:
        item.delivered_quantity = _qty(item.delivered_quantity + quantity)
        item.save(update_fields=['delivered_quantity'])

    if order.all_delivered:
        order.status = SalesOrder.Status.DELIVERED
        order.delivered_at = timezone.now()
        order.save(update_fields=['status', 'delivered_at', 'updated_at'])
        _log(order, 'delivered', f'出库完成：{", ".join(quantities)}', operator)
    else:
        order.status = SalesOrder.Status.PARTIAL_DELIVERED
        order.save(update_fields=['status', 'updated_at'])
        _log(order, 'partially_delivered', f'部分出库：{", ".join(quantities)}', operator)
    return order


@transaction.atomic
def create_sales_invoice(order, *, items=None, operator=None, doc_date=None,
                         note='', tax_rate=None):
    """按已出库数量开销售发票（可分批），完成即过账并生成应收。

    items 为空时对全部「已出库未开票」数量开票；否则 [{'item_id','quantity'}]。
    """
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status not in (
        SalesOrder.Status.PARTIAL_DELIVERED, SalesOrder.Status.DELIVERED,
    ):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能开票')

    order_items = {item.id: item for item in order.items.select_related('sku__product')}
    if items:
        selected = []
        for entry in items:
            item = order_items.get(entry.get('item_id'))
            if item is None:
                raise ValueError(f'开票明细包含不属于本单的条目：{entry.get("item_id")}')
            quantity = Decimal(entry.get('quantity') or 0)
            if quantity <= 0:
                raise ValueError('开票数量必须大于 0')
            if quantity > item.uninvoiced_quantity:
                raise ValueError(
                    f'{item.sku.code} 开票数量超出已出库未开票数'
                    f'（可开 {item.uninvoiced_quantity}，本次 {quantity}）'
                )
            selected.append((item, _qty(quantity)))
    else:
        selected = [
            (item, item.uninvoiced_quantity)
            for item in order.items.select_related('sku__product')
            if item.uninvoiced_quantity > 0
        ]
    if not selected:
        raise ValueError('没有可开票的已出库数量')

    schema = default_schema()
    invoice = Invoice.objects.create(
        doc_no=next_number('sales_invoice'),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date or timezone.localdate(),
        schema=schema,
        currency=order.currency,
        conversion_rate=order.conversion_rate or 1,
        partner=order.partner,
        payment_term=order.payment_term,
        sales_order=order,
        description=note or f'销售订单 {order.code}',
        created_by=operator,
        org=order.org,
    )
    for index, (item, quantity) in enumerate(selected, start=1):
        rate = item.tax_rate if tax_rate is None else Decimal(tax_rate)
        InvoiceLine.objects.create(
            invoice=invoice, line_no=index, product=item.sku.product, sku=item.sku,
            quantity=quantity, unit_price=item.effective_unit_price,
            tax_rate=rate, sales_order_item=item,
            description=item.description or item.sku.code,
        )
    apply_action(invoice, DocAction.COMPLETE, operator=operator)
    invoice.refresh_from_db()

    for item, quantity in selected:
        item.invoiced_quantity = _qty(item.invoiced_quantity + quantity)
        item.save(update_fields=['invoiced_quantity'])

    if order.all_delivered and order.all_invoiced:
        order.status = SalesOrder.Status.INVOICED
        order.invoiced_at = timezone.now()
        order.save(update_fields=['status', 'invoiced_at', 'updated_at'])
        _log(order, 'invoiced', f'开票完成 {invoice.doc_no}', operator)
    else:
        _log(order, 'partially_invoiced', f'部分开票 {invoice.doc_no}', operator)
    return invoice


@transaction.atomic
def create_sales_return(invoice, *, items, operator=None, warehouse=None,
                        return_stock=True, complete=True, doc_date=None, note=''):
    """销售退货：红字销售发票（默认直接过账）+ 可选客户退货入库。

    items: [{'line_id': 发票行 id, 'quantity': Decimal}]；库存退回要求整数基本单位。
    红字发票过账后由 finance.ensure_receivable 冲减原发票应收，余款转退款应付。
    """
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.direction != Invoice.Direction.SALES:
        raise ValueError('只有销售发票可以退货')
    if invoice.is_return:
        raise ValueError('红字发票不能再退货')
    if invoice.doc_status not in MATCHED_STATUSES:
        raise ValueError('只有已完成/关闭的销售发票可以退货')
    if not items:
        raise ValueError('请提供退货明细')

    lines_by_id = {line.id: line for line in invoice.lines.select_related('sku', 'product')}
    normalized = []
    stock_lines = []
    for entry in items:
        line = lines_by_id.get(entry.get('line_id'))
        if line is None:
            raise ValueError(f'退货明细包含不属于本发票的行：{entry.get("line_id")}')
        if line.sku_id is None:
            raise ValueError(f'第 {line.line_no} 行缺少 SKU，不能退货')
        quantity = _qty(Decimal(entry.get('quantity') or 0))
        if quantity <= 0:
            raise ValueError('退货数量必须大于 0')
        returned = returned_quantity(invoice, line)
        if returned + quantity > line.quantity:
            raise ValueError(
                f'{line.sku.code} 退货数量超出可退数（可退 {line.quantity - returned}，本次 {quantity}）'
            )
        if quantity != quantity.to_integral_value():
            raise ValueError(f'{line.sku.code} 的退货数量必须为整数（库存按基本单位整数入账）')
        normalized.append((line, quantity))
        stock_lines.append({'sku': line.sku, 'quantity': int(quantity)})

    if return_stock:
        warehouse = warehouse or (invoice.sales_order.warehouse if invoice.sales_order_id else None)
        warehouse = warehouse or _default_warehouse()
        if warehouse is None:
            raise ValueError('库存退货必须指定仓库')
        inout = create_inout(
            io_type=InOut.Type.CUSTOMER_RETURN, doc_date=doc_date or timezone.localdate(),
            warehouse=warehouse, lines=stock_lines, operator=operator,
            partner=invoice.partner, source_doc=invoice.doc_no,
            description=f'销售退货 {invoice.doc_no}',
        )
        apply_action(inout, DocAction.COMPLETE, operator=operator)

    red = Invoice.objects.create(
        doc_no=next_number('sales_invoice'),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date or timezone.localdate(),
        schema=invoice.schema,
        currency=invoice.currency,
        conversion_rate=invoice.conversion_rate,
        partner=invoice.partner,
        payment_term=invoice.payment_term,
        sales_order=invoice.sales_order,
        is_return=True,
        return_of=invoice,
        description=note or f'销售退货 {invoice.doc_no}',
        created_by=operator,
        org=invoice.org,
    )
    for line, quantity in normalized:
        InvoiceLine.objects.create(
            invoice=red, line_no=len(red.lines.all()) + 1,
            product=line.product, sku=line.sku, description=line.description,
            quantity=quantity, unit_price=line.unit_price, tax_rate=line.tax_rate,
            tax=line.tax, sales_order_item=line.sales_order_item,
        )
    if complete:
        red = apply_action(red, DocAction.COMPLETE, operator=operator)
    red.refresh_from_db()
    return red


def returned_quantity(invoice, line):
    """原发票行已退货数量（按同 SKU 汇总已完成红字销售发票行）。"""
    total = InvoiceLine.objects.filter(
        invoice__return_of=invoice,
        invoice__doc_status__in=MATCHED_STATUSES,
        sku=line.sku,
    ).aggregate(total=Sum('quantity'))['total']
    return Decimal(total or 0)


@transaction.atomic
def close_order(order, operator=None):
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != SalesOrder.Status.INVOICED:
        raise ValueError(f'当前状态（{order.get_status_display()}）不能关闭')
    order.status = SalesOrder.Status.CLOSED
    order.closed_at = timezone.now()
    order.save(update_fields=['status', 'closed_at', 'updated_at'])
    _log(order, 'closed', f'销售订单 {order.code} 已关闭', operator)
    return order


@transaction.atomic
@transaction.atomic
def cancel_order(order, operator=None, reason=''):
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status not in (SalesOrder.Status.DRAFT, SalesOrder.Status.CONFIRMED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能取消')
    if order.items.filter(delivered_quantity__gt=0).exists():
        raise ValueError('已有出库记录的销售订单不能取消')
    order.status = SalesOrder.Status.CANCELLED
    order.cancelled_at = timezone.now()
    order.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    _log(
        order, 'cancelled',
        f'取消销售订单 {order.code}' + (f'：{reason}' if reason else ''), operator,
    )
    from workflow.services import cancel_pending_approvals

    cancel_pending_approvals(order, operator=operator)
    return order


@transaction.atomic
def delete_order(order):
    from workflow.services import pending_approval_for, purge_approvals

    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != SalesOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的销售订单可以删除')
    if order.invoices.exists():
        raise ValueError('已开票的销售订单不能删除')
    if pending_approval_for(order) is not None:
        raise ValueError('待审批的销售订单不能删除，请先取消')
    purge_approvals(order)
    order.delete()


def order_summary(order):
    """订单履约概览：按行输出未出库/未开票数量与汇总金额。"""
    items = []
    for item in order.items.select_related('sku'):
        items.append({
            'item_id': item.id,
            'sku_code': item.sku.code,
            'quantity': str(item.quantity),
            'delivered_quantity': str(item.delivered_quantity),
            'invoiced_quantity': str(item.invoiced_quantity),
            'undelivered_quantity': str(item.undelivered_quantity),
            'uninvoiced_quantity': str(item.uninvoiced_quantity),
        })
    return {
        'order': order,
        'items': items,
        'all_delivered': order.all_delivered,
        'all_invoiced': order.all_invoiced,
    }


def receivable_summary(invoice):
    """销售发票应收概览（无应收时返回 None）。"""
    receivable = getattr(invoice, 'receivable', None)
    if receivable is None:
        return None
    return {
        'code': receivable.code,
        'amount': str(receivable.amount),
        'received_amount': str(receivable.received_amount),
        'open_amount': str(receivable.open_amount),
        'status': receivable.status,
        'due_date': receivable.due_date.isoformat() if receivable.due_date else '',
    }


# ---------------------------------------------------------------------------
# M3 遗留第 4 项补强：分期开票计划（对标 C_InvoiceSchedule）
# ---------------------------------------------------------------------------

SCHEDULE_OPEN = (
    InvoiceSchedule.Status.PLANNED, InvoiceSchedule.Status.BLOCKED,
)
# 待交付行的备注由系统写入缺口说明，出票时按这个前缀识别并清掉，不能误删用户自填备注
SCHEDULE_BLOCK_PREFIX = '待交付：'
INVOICEABLE_STATUSES = (
    SalesOrder.Status.PARTIAL_DELIVERED, SalesOrder.Status.DELIVERED,
)


def _parse_date(value):
    """把入参日期归一成 date（接受 date / ISO 字符串 / None）。"""
    if value is None or value == '':
        return None
    if isinstance(value, str):
        return timezone.datetime.strptime(value[:10], '%Y-%m-%d').date()
    return value


def _schedule_row_plan(row, order):
    """算出计划行应开的 [{'item_id','quantity'}] 与不足说明。

    返回 (items, shortage)：shortage 为 None 表示可开；否则是「本次可开数量不足」
    的说明（已出库未开票数小于计划数），由调用方把该行标为待交付。
    """
    items_by_id = {item.id: item for item in order.items.select_related('sku')}
    plan = []
    if row.basis == InvoiceSchedule.Basis.PERCENT:
        ratio = Decimal(row.percent or 0) / Decimal('100')
        if ratio <= 0:
            return [], '本期开票比例必须大于 0'
        for item in order.items.select_related('sku'):
            want = _qty(item.quantity * ratio)
            if want <= 0:
                continue
            plan.append({'item': item, 'quantity': want})
    else:
        entries = row.line_plan or []
        if not entries:
            return [], '本期里程碑数量为空'
        seen = set()
        for entry in entries:
            item = items_by_id.get(entry.get('item_id'))
            if item is None:
                return [], f'开票计划包含不属于本单的明细：{entry.get("item_id")}'
            if item.id in seen:
                return [], f'{item.sku.code} 在本期里程碑里重复出现'
            seen.add(item.id)
            quantity = _qty(entry.get('quantity') or 0)
            if quantity <= 0:
                return [], '里程碑数量必须大于 0'
            if quantity > item.quantity:
                return [], f'{item.sku.code} 里程碑数量超出订单数量（{item.quantity}）'
            plan.append({'item': item, 'quantity': quantity})

    shortages = [
        f'{entry["item"].sku.code} 计划 {entry["quantity"]}，'
        f'已出库未开票仅 {entry["item"].uninvoiced_quantity}'
        for entry in plan
        if entry['quantity'] > entry['item'].uninvoiced_quantity
    ]
    if shortages:
        return [], '；'.join(shortages)
    items = [
        {'item_id': entry['item'].id, 'quantity': str(entry['quantity'])}
        for entry in plan
        if entry['quantity'] > 0
    ]
    if not items:
        return [], '本期没有可开票数量'
    return items, None


@transaction.atomic
def set_invoice_schedule(order, rows, *, operator=None, replace=True):
    """重建销售订单的分期开票计划。

    rows: [{'planned_date', 'percent'} 或 {'planned_date', 'line_plan': [
        {'item_id', 'quantity'}], 'title', 'note'}]。
    已开票/已取消的历史行保留作留痕，replace 只清理未终结（待开票/待交付）的行。
    """
    order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in (SalesOrder.Status.CANCELLED, SalesOrder.Status.CLOSED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能维护开票计划')

    normalized = []
    percent_total = Decimal('0')
    items_by_id = {item.id: item for item in order.items.select_related('sku')}
    for index, raw in enumerate(rows or [], start=1):
        planned_date = _parse_date(raw.get('planned_date'))
        if planned_date is None:
            raise ValueError(f'第 {index} 期缺少计划开票日期')
        title = (raw.get('title') or '').strip()[:100]
        note = (raw.get('note') or '').strip()[:300]
        line_plan = raw.get('line_plan')
        if raw.get('percent') not in (None, ''):
            percent = Decimal(str(raw['percent']))
            if percent <= 0 or percent > Decimal('100'):
                raise ValueError(f'第 {index} 期开票比例须在 0~100 之间')
            percent_total += percent
            normalized.append({
                'basis': InvoiceSchedule.Basis.PERCENT, 'percent': percent,
                'line_plan': [], 'planned_date': planned_date,
                'title': title, 'note': note,
            })
        else:
            entries = []
            for entry in (line_plan or []):
                item = items_by_id.get(entry.get('item_id'))
                if item is None:
                    raise ValueError(
                        f'第 {index} 期里程碑包含不属于本单的明细：{entry.get("item_id")}'
                    )
                quantity = _qty(entry.get('quantity') or 0)
                if quantity <= 0:
                    raise ValueError(f'第 {index} 期里程碑数量必须大于 0')
                if quantity > item.quantity:
                    raise ValueError(
                        f'第 {index} 期 {item.sku.code} 里程碑数量 {quantity} '
                        f'超出订单数量 {item.quantity}'
                    )
                entries.append({'item_id': item.id, 'quantity': str(quantity)})
            if not entries:
                raise ValueError(f'第 {index} 期需给出开票比例或里程碑数量')
            normalized.append({
                'basis': InvoiceSchedule.Basis.MILESTONE, 'percent': None,
                'line_plan': entries, 'planned_date': planned_date,
                'title': title, 'note': note,
            })

    if replace:
        order.invoice_schedules.filter(status__in=SCHEDULE_OPEN).delete()
    else:
        open_percents = sum(
            (row.percent or Decimal('0'))
            for row in order.invoice_schedules.filter(
                status__in=SCHEDULE_OPEN, basis=InvoiceSchedule.Basis.PERCENT,
            )
        )
        percent_total += open_percents
    if percent_total > Decimal('100'):
        raise ValueError(f'按比例开票计划合计 {percent_total}% 超出 100%')

    seq = order.invoice_schedules.order_by('-seq').values_list('seq', flat=True).first() or 0
    created = []
    for plan in normalized:
        seq += 1
        created.append(InvoiceSchedule.objects.create(
            order=order, seq=seq, planned_date=plan['planned_date'],
            title=plan['title'], basis=plan['basis'], percent=plan['percent'],
            line_plan=plan['line_plan'], note=plan['note'],
            status=InvoiceSchedule.Status.PLANNED,
            created_by=operator, org=order.org, department=order.department,
        ))
    if created:
        _log(
            order, 'schedule_set',
            f'维护分期开票计划 {len(created)} 期'
            + ('（合计 %s%%）' % percent_total if percent_total else ''),
            operator,
        )
    return created


def generate_scheduled_invoice(row, *, operator=None, doc_date=None):
    """按到期计划行开一张销售发票；数量不足时把该行标为「待交付」后再报错。"""
    with transaction.atomic():
        locked = InvoiceSchedule.objects.select_for_update().get(pk=row.pk)
        if locked.status not in SCHEDULE_OPEN:
            raise ValueError(f'第 {locked.seq} 期已是{locked.get_status_display()}，不能重复开票')
        order = SalesOrder.objects.select_for_update().get(pk=locked.order_id)
        as_of = _parse_date(doc_date) or timezone.localdate()
        if locked.planned_date > as_of:
            raise ValueError(
                f'第 {locked.seq} 期计划开票日期 {locked.planned_date} 未到（当日 {as_of}）'
            )
        if order.status not in INVOICEABLE_STATUSES:
            raise ValueError(
                f'订单 {order.code} 当前（{order.get_status_display()}）尚不能按计划开票'
            )
        items, shortage = _schedule_row_plan(locked, order)

    if shortage:
        # 计划本身没错，是交付还没跟上：留状态给下一轮，不把它算成失败
        InvoiceSchedule.objects.filter(pk=row.pk).update(
            status=InvoiceSchedule.Status.BLOCKED,
            note=f'{SCHEDULE_BLOCK_PREFIX}{shortage}'[:300],
        )
        raise ValueError(f'第 {row.seq} 期待交付：{shortage}')

    invoice = create_sales_invoice(
        order, items=items, operator=operator, doc_date=as_of,
        note=(locked.title or f'{order.code} 第{locked.seq}期开票计划'),
    )
    with transaction.atomic():
        fresh = InvoiceSchedule.objects.select_for_update().get(pk=row.pk)
        fresh.status = InvoiceSchedule.Status.INVOICED
        fresh.invoiced_invoice = invoice
        # 「待交付」时写进备注的是缺口说明（带前缀），出票后已作废；用户自己填的备注要保留
        if fresh.note.startswith(SCHEDULE_BLOCK_PREFIX):
            fresh.note = ''
        fresh.save(update_fields=['status', 'invoiced_invoice', 'note', 'updated_at'])
    _log(
        order, 'scheduled_invoiced',
        f'分期开票计划第 {locked.seq} 期 → {invoice.doc_no}', operator,
    )
    return invoice


@transaction.atomic
def skip_invoice_schedule(row, *, operator=None, reason=''):
    """取消一个未终结的开票计划行（已开票/已取消的行不动）。"""
    row = InvoiceSchedule.objects.select_for_update().get(pk=row.pk)
    if not row.is_open:
        raise ValueError(f'第 {row.seq} 期已是{row.get_status_display()}，不能取消')
    row.status = InvoiceSchedule.Status.SKIPPED
    row.note = (reason or row.note or '手工取消')[:300]
    row.save(update_fields=['status', 'note', 'updated_at'])
    _log(row.order, 'schedule_skipped', f'取消分期开票计划第 {row.seq} 期', operator)
    return row


def generate_due_scheduled_invoices(as_of=None, *, operator=None):
    """到期计划批量开票（Celery beat 与页面「一键开票」共用）。"""
    as_of = _parse_date(as_of) or timezone.localdate()
    open_rows = list(
        InvoiceSchedule.objects.filter(
            status__in=SCHEDULE_OPEN, planned_date__lte=as_of,
        ).select_related('order')
    )
    result = {
        'as_of': as_of.isoformat(), 'generated': 0, 'blocked': 0, 'failed': 0,
        'pending': InvoiceSchedule.objects.filter(
            status__in=SCHEDULE_OPEN, planned_date__gt=as_of,
        ).count(),
        'invoices': [], 'messages': [],
    }
    for row in open_rows:
        try:
            invoice = generate_scheduled_invoice(row, operator=operator, doc_date=as_of)
        except ValueError as exc:
            row.refresh_from_db()
            if row.status == InvoiceSchedule.Status.BLOCKED:
                result['blocked'] += 1
            else:
                result['failed'] += 1
            result['messages'].append(f'{row.order.code}#{row.seq}：{exc}')
            continue
        result['generated'] += 1
        result['invoices'].append(invoice.doc_no)
    return result


def schedule_line_display(rows):
    """里程碑行的 {item_id: quantity} 换成「商品名 ×数量」，供台账/详情展示。

    台账页只在打开维护弹窗时才取订单明细，列表侧必须有后端给的名称，
    否则会退化成「行 7 ×3」这种看不懂的编号。整批一次查询，不按行取。
    """
    ids = set()
    for row in rows:
        for entry in (row.line_plan or []):
            try:
                ids.add(int(entry.get('item_id') or 0))
            except (TypeError, ValueError):
                continue
    ids.discard(0)
    names = {}
    if ids:
        names = {
            item.id: (item.sku.product.title or item.sku.code)
            for item in SalesOrderItem.objects.filter(
                pk__in=ids,
            ).select_related('sku__product')
        }
    display = {}
    for row in rows:
        parts = []
        for entry in (row.line_plan or []):
            try:
                item_id = int(entry.get('item_id') or 0)
            except (TypeError, ValueError):
                continue
            parts.append(
                f'{names.get(item_id) or f"行{item_id}"} ×{(_qty(entry.get("quantity") or 0)).normalize()}'
            )
        if parts:
            display[row.id] = '，'.join(parts)
    return display


def schedule_summary(order):
    """开票计划概览：各行状态与比例/里程碑数量。"""
    rows = list(order.invoice_schedules.all())
    display = schedule_line_display(rows)
    return [{
        'id': row.id,
        'seq': row.seq,
        'planned_date': row.planned_date.isoformat(),
        'title': row.title,
        'basis': row.basis,
        'percent': str(row.percent) if row.percent is not None else '',
        'line_plan': row.line_plan,
        'line_plan_display': display.get(row.id, ''),
        'status': row.status,
        'status_display': row.get_status_display(),
        'invoice_no': row.invoiced_invoice.doc_no if row.invoiced_invoice_id else '',
        'note': row.note,
    } for row in rows]
