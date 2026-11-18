"""M3-2 采购申请与询价 + M3-3 三单匹配/批量发票/采购退货服务层。

Requisition：草稿 → 提交（D19 审批）→ 批准 → 转采购单。
RfQ：草稿 → 发出 → 供应商报价 → 比价 → 授标 → 转采购单。
三单匹配：采购发票 ↔ 采购单行 ↔ 收货行，差异写 MatchPO/MatchInv 并由过账记「采购价差」。
转单统一复用 `purchase.services.create_order`，不重复实现采购单逻辑。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from common_doc.doc_status import DocStatus
from common_doc.uom import integral_base_quantity
from core.services import next_number
from partners.models import BusinessPartner
from roles.data_scope import scope_kwargs

from .models import (
    InvoiceBatch,
    InvoiceBatchLine,
    MatchInv,
    MatchPO,
    RfQ,
    RfQInvite,
    RfQLine,
    RfQResponse,
    RfQResponseLine,
    RfQResponseTier,
    Requisition,
    RequisitionLine,
)

MONEY = Decimal('0.01')
PRICE = Decimal('0.000001')
SUPPLIER_TYPES = ('supplier', 'both')


def _decimal(value, default='0'):
    if value in (None, ''):
        return Decimal(default)
    return Decimal(str(value))


def _money(value):
    return _decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 采购申请
# ---------------------------------------------------------------------------

def _validate_requisition_items(items):
    if not items:
        raise ValueError('采购申请至少需要一条明细')
    seen = set()
    normalized = []
    for item in items:
        sku = item.get('sku')
        if sku is None:
            raise ValueError('明细必须指定 SKU')
        if sku.pk in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.pk)
        quantity = _decimal(item.get('quantity'))
        if quantity <= 0:
            raise ValueError('申请数量必须大于 0')
        estimated_price = _decimal(item.get('estimated_price'))
        if estimated_price < 0:
            raise ValueError('预估单价不能为负')
        normalized.append({
            'sku': sku, 'quantity': quantity, 'uom': item.get('uom'),
            'estimated_price': estimated_price, 'note': item.get('note', '') or '',
        })
    return normalized


def _requisition_total(items):
    return _money(sum(item['quantity'] * item['estimated_price'] for item in items))


@transaction.atomic
def create_requisition(*, items, operator=None, requester=None, warehouse=None,
                       partner=None, required_date=None, note=''):
    items = _validate_requisition_items(items)
    requisition = Requisition.objects.create(
        code=next_number('requisition'),
        requester=requester or operator,
        warehouse=warehouse,
        partner=partner,
        required_date=required_date,
        total_estimated_amount=_requisition_total(items),
        note=note or '',
        created_by=operator,
        **scope_kwargs(Requisition, operator),
    )
    for item in items:
        RequisitionLine.objects.create(
            requisition=requisition, sku=item['sku'], quantity=item['quantity'],
            uom=item['uom'], estimated_price=item['estimated_price'], note=item['note'],
        )
    return requisition


@transaction.atomic
def update_requisition(requisition, *, items=None, warehouse=None, partner=None,
                       required_date=None, note=None, operator=None):
    if requisition.status != Requisition.Status.DRAFT:
        raise ValueError('仅草稿状态的采购申请可以编辑')
    if items is not None:
        items = _validate_requisition_items(items)
        requisition.lines.all().delete()
        for item in items:
            RequisitionLine.objects.create(
                requisition=requisition, sku=item['sku'], quantity=item['quantity'],
                uom=item['uom'], estimated_price=item['estimated_price'], note=item['note'],
            )
        requisition.total_estimated_amount = _requisition_total(items)
    if warehouse is not None:
        requisition.warehouse = warehouse
    if partner is not None:
        requisition.partner = partner
    if required_date is not None:
        requisition.required_date = required_date
    if note is not None:
        requisition.note = note
    requisition.save()
    return requisition


@transaction.atomic
def submit_requisition(requisition, operator=None):
    """提交申请：命中 D19 审批策略则保持已提交，审批通过回调批准；否则直接批准。"""
    if requisition.status != Requisition.Status.DRAFT:
        raise ValueError(f'当前状态（{requisition.get_status_display()}）不能提交')
    requisition.status = Requisition.Status.SUBMITTED
    requisition.submitted_at = timezone.now()
    requisition.save(update_fields=['status', 'submitted_at', 'updated_at'])

    from workflow.services import request_approval
    record = request_approval(
        'requisition', requisition, operator=operator,
        ctx={
            'amount': str(requisition.total_estimated_amount),
            'partner_id': requisition.partner_id,
        },
    )
    if record is not None and record.status == 'pending':
        return requisition
    return _do_approve(requisition, operator)


def _do_approve(requisition, operator=None):
    if requisition.status != Requisition.Status.SUBMITTED:
        return requisition
    requisition.status = Requisition.Status.APPROVED
    requisition.approved_at = timezone.now()
    requisition.save(update_fields=['status', 'approved_at', 'updated_at'])
    return requisition


def _on_requisition_approval(action, record, operator):
    requisition = Requisition.objects.filter(pk=record.object_id).first()
    if requisition is None:
        return
    if action == 'approved':
        _do_approve(requisition, operator)
    elif action == 'rejected':
        if requisition.status == Requisition.Status.SUBMITTED:
            requisition.status = Requisition.Status.DRAFT
            requisition.submitted_at = None
            requisition.save(update_fields=['status', 'submitted_at', 'updated_at'])


def register_approval_handler():
    from workflow.services import register_handler
    register_handler('requisition', _on_requisition_approval)


@transaction.atomic
def cancel_requisition(requisition, operator=None, reason=''):
    if requisition.status not in (
        Requisition.Status.DRAFT,
        Requisition.Status.SUBMITTED,
        Requisition.Status.APPROVED,
    ):
        raise ValueError(f'当前状态（{requisition.get_status_display()}）不能取消')
    from workflow.services import cancel_pending_approvals
    cancel_pending_approvals(requisition, operator)
    requisition.status = Requisition.Status.CANCELLED
    requisition.cancelled_at = timezone.now()
    requisition.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    return requisition


@transaction.atomic
def delete_requisition(requisition):
    if requisition.status != Requisition.Status.DRAFT:
        raise ValueError('仅草稿状态的采购申请可以删除')
    from workflow.services import purge_approvals
    purge_approvals(requisition)
    requisition.delete()


def _integral_quantity_for(quantity, uom, sku):
    """折算为采购单所需的整数基本单位数量。"""
    if uom is not None:
        return integral_base_quantity(quantity, uom, sku.product)
    if quantity != quantity.to_integral_value():
        raise ValueError(f'{sku.code} 的数量必须为整数（库存按基本单位整数入账）')
    return int(quantity)


@transaction.atomic
def convert_requisition_to_order(requisition, *, operator=None, partner=None,
                                 warehouse=None, note=''):
    """批准后的申请转采购单（整单转换，明细数量/预估价带入）。"""
    if requisition.status != Requisition.Status.APPROVED:
        raise ValueError('仅已批准的采购申请可以转采购单')
    if requisition.purchase_order_id:
        raise ValueError('该采购申请已转过采购单')

    partner = partner or requisition.partner
    if partner is None:
        raise ValueError('请指定供应商后再转采购单')

    items = []
    for line in requisition.lines.select_related('sku__product', 'uom'):
        items.append({
            'sku': line.sku,
            'quantity': _integral_quantity_for(line.quantity, line.uom, line.sku),
            'unit_price': _money(line.estimated_price),
        })
    if not items:
        raise ValueError('采购申请没有明细，不能转采购单')

    from purchase.services import create_order
    order = create_order(
        partner=partner, items=items, operator=operator,
        warehouse=warehouse or requisition.warehouse,
        expected_date=requisition.required_date,
        note=note or f'由采购申请 {requisition.code} 转入',
    )
    requisition.status = Requisition.Status.CONVERTED
    requisition.purchase_order = order
    requisition.converted_at = timezone.now()
    requisition.save(update_fields=[
        'status', 'purchase_order', 'converted_at', 'updated_at',
    ])
    return order


# ---------------------------------------------------------------------------
# 询价
# ---------------------------------------------------------------------------

def _validate_supplier(partner):
    if partner is None:
        raise ValueError('供应商不能为空')
    if partner.type not in SUPPLIER_TYPES:
        raise ValueError('所选往来单位不是供应商/既供又客类型')
    if not partner.is_active:
        raise ValueError('供应商已停用')


def _validate_rfq_lines(lines):
    if not lines:
        raise ValueError('询价单至少需要一条明细')
    seen = set()
    normalized = []
    for entry in lines:
        sku = entry.get('sku')
        if sku is None:
            raise ValueError('询价明细必须指定 SKU')
        if sku.pk in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.pk)
        quantity = _decimal(entry.get('quantity'))
        if quantity <= 0:
            raise ValueError('询价数量必须大于 0')
        target_price = entry.get('target_price')
        if target_price not in (None, ''):
            target_price = _decimal(target_price)
            if target_price < 0:
                raise ValueError('目标单价不能为负')
        else:
            target_price = None
        normalized.append({
            'sku': sku, 'quantity': quantity, 'uom': entry.get('uom'),
            'target_price': target_price, 'required_date': entry.get('required_date'),
            'note': entry.get('note', '') or '',
        })
    return normalized


@transaction.atomic
def create_rfq(*, lines, suppliers, operator=None, requisition=None, warehouse=None,
               currency=None, due_date=None, note=''):
    if requisition is not None and requisition.status != Requisition.Status.APPROVED:
        raise ValueError('仅已批准的采购申请可以发起询价')
    suppliers = list(suppliers or [])
    if not suppliers:
        raise ValueError('请至少邀请一家供应商')
    for partner in suppliers:
        _validate_supplier(partner)
    if len({partner.pk for partner in suppliers}) != len(suppliers):
        raise ValueError('受邀供应商不能重复')

    if not lines and requisition is not None:
        lines = [
            {
                'sku': line.sku, 'quantity': line.quantity, 'uom': line.uom,
                'target_price': line.estimated_price,
                'required_date': requisition.required_date, 'note': line.note,
            }
            for line in requisition.lines.select_related('sku', 'uom')
        ]
    lines = _validate_rfq_lines(lines)

    rfq = RfQ.objects.create(
        code=next_number('rfq'),
        requisition=requisition,
        buyer=operator,
        warehouse=warehouse or (requisition.warehouse if requisition else None),
        currency=currency,
        due_date=due_date,
        note=note or '',
        created_by=operator,
        **scope_kwargs(RfQ, operator),
    )
    for entry in lines:
        RfQLine.objects.create(
            rfq=rfq, sku=entry['sku'], quantity=entry['quantity'], uom=entry['uom'],
            target_price=entry['target_price'], required_date=entry['required_date'],
            note=entry['note'],
        )
    for partner in suppliers:
        RfQInvite.objects.create(rfq=rfq, partner=partner)
    return rfq


@transaction.atomic
def update_rfq(rfq, *, lines=None, suppliers=None, warehouse=None, currency=None,
               due_date=None, note=None, operator=None):
    if rfq.status != RfQ.Status.DRAFT:
        raise ValueError('仅草稿状态的询价单可以编辑')
    if lines is not None:
        lines = _validate_rfq_lines(lines)
        rfq.lines.all().delete()
        for entry in lines:
            RfQLine.objects.create(
                rfq=rfq, sku=entry['sku'], quantity=entry['quantity'], uom=entry['uom'],
                target_price=entry['target_price'], required_date=entry['required_date'],
                note=entry['note'],
            )
    if suppliers is not None:
        suppliers = list(suppliers)
        if not suppliers:
            raise ValueError('请至少邀请一家供应商')
        for partner in suppliers:
            _validate_supplier(partner)
        if len({partner.pk for partner in suppliers}) != len(suppliers):
            raise ValueError('受邀供应商不能重复')
        rfq.invites.all().delete()
        for partner in suppliers:
            RfQInvite.objects.create(rfq=rfq, partner=partner)
    if warehouse is not None:
        rfq.warehouse = warehouse
    if currency is not None:
        rfq.currency = currency
    if due_date is not None:
        rfq.due_date = due_date
    if note is not None:
        rfq.note = note
    rfq.save()
    return rfq


@transaction.atomic
def send_rfq(rfq, operator=None):
    if rfq.status != RfQ.Status.DRAFT:
        raise ValueError(f'当前状态（{rfq.get_status_display()}）不能发出询价')
    if not rfq.invites.exists():
        raise ValueError('询价单没有受邀供应商')
    if not rfq.lines.exists():
        raise ValueError('询价单没有明细')
    rfq.status = RfQ.Status.SENT
    rfq.sent_at = timezone.now()
    rfq.save(update_fields=['status', 'sent_at', 'updated_at'])
    return rfq


def _validate_rfq_tiers(raw_tiers):
    """校验并规范化报价阶梯：区间左闭右闭、不重叠、无上限档最多一条且必须最高。"""
    tiers = []
    for raw in raw_tiers or []:
        min_quantity = _decimal(raw.get('min_quantity'))
        if min_quantity <= 0:
            raise ValueError('阶梯起订量必须大于 0')
        max_quantity = raw.get('max_quantity')
        if max_quantity in (None, ''):
            max_quantity = None
        else:
            max_quantity = _decimal(max_quantity)
            if max_quantity < min_quantity:
                raise ValueError('阶梯截止量不能小于起订量')
        unit_price = _decimal(raw.get('unit_price'))
        if unit_price < 0:
            raise ValueError('阶梯单价不能为负')
        tiers.append({
            'min_quantity': min_quantity,
            'max_quantity': max_quantity,
            'unit_price': unit_price,
            'lead_time_days': int(raw.get('lead_time_days') or 0),
            'note': raw.get('note', '') or '',
        })
    tiers.sort(key=lambda row: row['min_quantity'])
    previous = None
    for index, tier in enumerate(tiers):
        if previous is not None:
            if previous['min_quantity'] == tier['min_quantity']:
                raise ValueError('阶梯起订量不能重复')
            if previous['max_quantity'] is None:
                raise ValueError('无上限阶梯只能有一条，且必须为最高档')
            if tier['min_quantity'] <= previous['max_quantity']:
                raise ValueError('阶梯区间不能重叠')
        if tier['max_quantity'] is None and index != len(tiers) - 1:
            raise ValueError('无上限阶梯只能有一条，且必须为最高档')
        previous = tier
    return tiers


def _price_with_tiers(unit_price, tiers, quantity):
    """按数量取适用单价：命中阶梯区间用阶梯价，否则回退基础单价。"""
    qty = _decimal(quantity)
    for tier in tiers:
        if qty >= tier['min_quantity'] and (
            tier['max_quantity'] is None or qty <= tier['max_quantity']
        ):
            return tier['unit_price']
    return _decimal(unit_price)


@transaction.atomic
def record_response(rfq, *, partner, items, operator=None, valid_until=None, note=''):
    """录入/更新供应商报价（草稿）；同一供应商一份报价，提交后不可再改。"""
    if rfq.status != RfQ.Status.SENT:
        raise ValueError(f'当前状态（{rfq.get_status_display()}）不能录入报价')
    if not rfq.invites.filter(partner=partner).exists():
        raise ValueError('该供应商未被邀请，不能报价')
    if not items:
        raise ValueError('报价单至少需要一条明细')

    response = RfQResponse.objects.filter(rfq=rfq, partner=partner).first()
    if response is not None and response.status == RfQResponse.Status.SUBMITTED:
        raise ValueError('该供应商报价已提交，不能修改')

    rfq_lines = {line.pk: line for line in rfq.lines.all()}
    normalized = []
    seen = set()
    for entry in items:
        line = rfq_lines.get(entry.get('rfq_line_id'))
        if line is None:
            raise ValueError(f'报价行不属于本询价单：{entry.get("rfq_line_id")}')
        if line.pk in seen:
            raise ValueError(f'询价行重复报价：{line.sku.code}')
        seen.add(line.pk)
        unit_price = _decimal(entry.get('unit_price'))
        if unit_price < 0:
            raise ValueError('报价单价不能为负')
        quantity = _decimal(entry.get('quantity'), default=str(line.quantity))
        if quantity <= 0:
            raise ValueError('报价数量必须大于 0')
        tiers = _validate_rfq_tiers(entry.get('tiers'))
        normalized.append({
            'rfq_line': line, 'quantity': quantity, 'unit_price': unit_price,
            'lead_time_days': int(entry.get('lead_time_days') or 0),
            'note': entry.get('note', '') or '',
            'tiers': tiers,
        })

    if response is None:
        response = RfQResponse.objects.create(
            rfq=rfq, partner=partner, created_by=operator,
            valid_until=valid_until, note=note or '',
        )
    else:
        response.lines.all().delete()
        if valid_until is not None:
            response.valid_until = valid_until
        if note is not None:
            response.note = note
    total_amount = Decimal('0')
    for entry in normalized:
        tiers = entry.pop('tiers')
        quote_line = RfQResponseLine.objects.create(response=response, **entry)
        for tier in tiers:
            RfQResponseTier.objects.create(line=quote_line, **tier)
        total_amount += entry['quantity'] * _price_with_tiers(
            entry['unit_price'], tiers, entry['quantity'],
        )
    response.total_amount = _money(total_amount)
    response.save()
    return response


@transaction.atomic
def submit_response(response, operator=None):
    if response.status != RfQResponse.Status.DRAFT:
        raise ValueError(f'当前状态（{response.get_status_display()}）不能提交')
    if not response.lines.exists():
        raise ValueError('报价单没有明细')
    response.status = RfQResponse.Status.SUBMITTED
    response.submitted_at = timezone.now()
    response.save(update_fields=['status', 'submitted_at', 'updated_at'])
    return response


def compare_rfq(rfq):
    """比价：按询价需求数量取有效单价（命中阶梯用阶梯价），从低到高标记最优。"""
    responses = list(
        rfq.responses.filter(status=RfQResponse.Status.SUBMITTED)
        .select_related('partner').prefetch_related('lines__tiers')
    )
    line_map = {
        line.pk: line
        for line in rfq.lines.select_related('sku', 'uom')
    }
    by_line = {}
    for response in responses:
        for quote in response.lines.all():
            line = line_map.get(quote.rfq_line_id)
            if line is None:
                continue
            tiers = [
                {
                    'min_quantity': tier.min_quantity,
                    'max_quantity': tier.max_quantity,
                    'unit_price': tier.unit_price,
                    'lead_time_days': tier.lead_time_days,
                }
                for tier in quote.tiers.all()
            ]
            effective = _price_with_tiers(quote.unit_price, tiers, line.quantity)
            by_line.setdefault(quote.rfq_line_id, []).append({
                'response': response,
                'partner': response.partner,
                'unit_price': quote.unit_price,
                'effective_unit_price': effective,
                'quantity': quote.quantity,
                'demand_quantity': line.quantity,
                'lead_time_days': quote.lead_time_days,
                'amount': line.quantity * effective,
                'tiers': tiers,
            })
    lines = []
    for line in rfq.lines.select_related('sku', 'uom'):
        quotes = sorted(
            by_line.get(line.pk, []),
            key=lambda row: (row['effective_unit_price'], row['partner'].pk),
        )
        for index, quote in enumerate(quotes):
            quote['is_best'] = index == 0
        lines.append({'line': line, 'quotes': quotes})
    return {'lines': lines, 'responses': responses}


@transaction.atomic
def award_rfq(rfq, response, operator=None):
    if rfq.status != RfQ.Status.SENT:
        raise ValueError(f'当前状态（{rfq.get_status_display()}）不能授标')
    if response.rfq_id != rfq.pk:
        raise ValueError('报价单不属于本询价单')
    if response.status != RfQResponse.Status.SUBMITTED:
        raise ValueError('只能对已提交的报价授标')
    quoted_line_ids = set(response.lines.values_list('rfq_line_id', flat=True))
    missing = rfq.lines.exclude(pk__in=quoted_line_ids)
    if missing.exists():
        raise ValueError(f'报价未覆盖全部询价行：{", ".join(missing.values_list("sku__code", flat=True))}')
    rfq.awarded_response = response
    rfq.status = RfQ.Status.AWARDED
    rfq.awarded_at = timezone.now()
    rfq.save(update_fields=['awarded_response', 'status', 'awarded_at', 'updated_at'])
    return rfq


@transaction.atomic
def convert_rfq_to_order(rfq, *, operator=None, warehouse=None, note=''):
    if rfq.status != RfQ.Status.AWARDED:
        raise ValueError('仅已授标的询价单可以转采购单')
    if rfq.purchase_order_id:
        raise ValueError('该询价单已转过采购单')
    response = rfq.awarded_response
    if response is None:
        raise ValueError('询价单没有中标报价')

    items = []
    for quote in response.lines.select_related(
        'rfq_line__sku__product', 'rfq_line__uom',
    ).prefetch_related('tiers'):
        line = quote.rfq_line
        items.append({
            'sku': line.sku,
            'quantity': _integral_quantity_for(quote.quantity, line.uom, line.sku),
            'unit_price': _money(quote.effective_unit_price(quote.quantity)),
        })
    if not items:
        raise ValueError('中标报价没有明细，不能转采购单')

    from purchase.services import create_order
    order = create_order(
        partner=response.partner, items=items, operator=operator,
        warehouse=warehouse or rfq.warehouse,
        note=note or f'由询价单 {rfq.code} 授标转入',
    )
    rfq.status = RfQ.Status.CONVERTED
    rfq.purchase_order = order
    rfq.converted_at = timezone.now()
    rfq.save(update_fields=['status', 'purchase_order', 'converted_at', 'updated_at'])
    return order


@transaction.atomic
def cancel_rfq(rfq, operator=None, reason=''):
    if rfq.status not in (RfQ.Status.DRAFT, RfQ.Status.SENT, RfQ.Status.AWARDED):
        raise ValueError(f'当前状态（{rfq.get_status_display()}）不能取消')
    rfq.status = RfQ.Status.CANCELLED
    rfq.cancelled_at = timezone.now()
    rfq.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    return rfq


@transaction.atomic
def delete_rfq(rfq):
    if rfq.status not in (RfQ.Status.DRAFT, RfQ.Status.CANCELLED):
        raise ValueError('仅草稿或已取消的询价单可以删除')
    rfq.delete()


def resolve_partners(partner_ids):
    partners = list(BusinessPartner.objects.filter(pk__in=partner_ids))
    if len(partners) != len(set(partner_ids)):
        raise ValueError('部分供应商不存在')
    return partners


# ---------------------------------------------------------------------------
# M3-3 三单匹配（采购单 ↔ 收货 ↔ 发票）
# ---------------------------------------------------------------------------

MATCHED_STATUSES = (DocStatus.COMPLETED, DocStatus.CLOSED)


def _received_quantity_for_item(item):
    """采购单行累计收货数量（以采购单行快照为准）。"""
    return Decimal(item.received_quantity)


def _invoiced_quantity_before(item, invoice):
    """同一采购单行在其它已完成采购发票上的累计开票数量。"""
    from accounting.models import InvoiceLine

    total = InvoiceLine.objects.filter(
        purchase_order_item=item,
        invoice__direction='purchase',
        invoice__is_return=False,
        invoice__doc_status__in=MATCHED_STATUSES,
    ).exclude(invoice=invoice).aggregate(total=Sum('quantity'))['total']
    return Decimal(total or 0)


def _receipt_lines_for_line(line):
    from warehouse.models import InOut, InOutLine

    item = line.purchase_order_item
    if item is None:
        return InOutLine.objects.none()
    return (
        InOutLine.objects.filter(
            inout__io_type=InOut.Type.PURCHASE_RECEIPT,
            inout__source_doc=item.order.code,
            inout__doc_status__in=MATCHED_STATUSES,
            sku=line.sku,
        )
        .select_related('inout')
        .order_by('id')
    )


@transaction.atomic
def run_match(invoice):
    """生成/刷新发票行的 MatchPO/MatchInv（幂等，覆盖旧结果）。"""
    from accounting.models import Invoice, InvoiceLine

    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.direction != Invoice.Direction.PURCHASE:
        raise ValueError('只有采购发票可以执行三单匹配')
    invoice = Invoice.objects.prefetch_related('lines').get(pk=invoice.pk)
    MatchPO.objects.filter(invoice_line__invoice=invoice).delete()
    MatchInv.objects.filter(invoice_line__invoice=invoice).delete()

    rows = []
    for line in invoice.lines.select_related('purchase_order_item__order', 'sku').all():
        item = line.purchase_order_item
        if item is None:
            continue
        ordered = Decimal(item.quantity)
        received = _received_quantity_for_item(item)
        prior = _invoiced_quantity_before(item, invoice)
        available = max(received - prior, Decimal('0'))
        invoiced = Decimal(line.quantity)
        qty_diff = invoiced - available
        po_price = Decimal(item.unit_price)
        price_diff = (line.net_amount - po_price * invoiced).quantize(
            MONEY, rounding=ROUND_HALF_UP,
        )
        qty_ok = qty_diff == 0
        price_ok = price_diff == 0
        if qty_ok and price_ok:
            status = MatchPO.Status.MATCHED
        elif not qty_ok and not price_ok:
            status = MatchPO.Status.BOTH
        elif not qty_ok:
            status = MatchPO.Status.QTY_DIFF
        else:
            status = MatchPO.Status.PRICE_DIFF
        MatchPO.objects.create(
            invoice_line=line,
            purchase_order_item=item,
            ordered_quantity=ordered,
            received_quantity=received,
            invoiced_quantity=invoiced,
            quantity_diff=qty_diff,
            po_unit_price=po_price,
            invoice_unit_price=line.unit_price,
            price_diff_amount=price_diff,
            status=status,
            note='' if status == MatchPO.Status.MATCHED else '数量/价格与采购单不一致',
        )

        receipt_qty = Decimal('0')
        receipt_line = None
        for candidate in _receipt_lines_for_line(line):
            receipt_line = candidate
            receipt_qty += Decimal(candidate.confirmed_quantity or candidate.quantity)
        inv_diff = invoiced - receipt_qty
        MatchInv.objects.create(
            invoice_line=line,
            inout_line=receipt_line,
            received_quantity=receipt_qty,
            invoiced_quantity=invoiced,
            quantity_diff=inv_diff,
            amount_diff=price_diff,
            status=MatchInv.Status.MATCHED if inv_diff == 0 else MatchInv.Status.QTY_DIFF,
            note='' if inv_diff == 0 else '开票数量与收货数量不一致',
        )
        rows.append({
            'invoice_line': line,
            'status': status,
            'quantity_diff': qty_diff,
            'price_diff_amount': price_diff,
        })

    return {
        'invoice': invoice,
        'lines': rows,
        'has_diff': any(row['status'] != MatchPO.Status.MATCHED for row in rows),
        'matched_count': sum(1 for row in rows if row['status'] == MatchPO.Status.MATCHED),
        'line_count': len(rows),
    }


def match_summary(invoice):
    """匹配结果摘要（不写库）：供详情/列表展示。"""
    po_rows = list(
        MatchPO.objects.filter(invoice_line__invoice=invoice)
        .select_related('invoice_line', 'purchase_order_item__sku')
    )
    inv_rows = list(
        MatchInv.objects.filter(invoice_line__invoice=invoice)
        .select_related('invoice_line', 'inout_line')
    )
    return {
        'has_diff': any(row.status != MatchPO.Status.MATCHED for row in po_rows),
        'matched_count': sum(1 for row in po_rows if row.status == MatchPO.Status.MATCHED),
        'line_count': len(po_rows),
        'po': [
            {
                'invoice_line_id': row.invoice_line_id,
                'purchase_order_item_id': row.purchase_order_item_id,
                'ordered_quantity': str(row.ordered_quantity),
                'received_quantity': str(row.received_quantity),
                'invoiced_quantity': str(row.invoiced_quantity),
                'quantity_diff': str(row.quantity_diff),
                'po_unit_price': str(row.po_unit_price),
                'invoice_unit_price': str(row.invoice_unit_price),
                'price_diff_amount': str(row.price_diff_amount),
                'status': row.status,
                'status_display': row.get_status_display(),
                'note': row.note,
            }
            for row in po_rows
        ],
        'inv': [
            {
                'invoice_line_id': row.invoice_line_id,
                'inout_line_id': row.inout_line_id,
                'received_quantity': str(row.received_quantity),
                'invoiced_quantity': str(row.invoiced_quantity),
                'quantity_diff': str(row.quantity_diff),
                'amount_diff': str(row.amount_diff),
                'status': row.status,
                'status_display': row.get_status_display(),
                'note': row.note,
            }
            for row in inv_rows
        ],
    }


def sync_payable_from_invoices(purchase_order):
    """按已过账采购/退货发票校正应付子账（幂等）。

    应付基数 = 累计收货价值（采购单价）+ 已开票部分价差 − 已过账退货金额；
    未开票收货仍按采购单价暂估。没有应付记录时跳过。
    """
    from accounting.models import Invoice, InvoiceLine
    from finance.models import Payable

    if isinstance(purchase_order, int):
        from purchase.models import PurchaseOrder

        purchase_order = PurchaseOrder.objects.filter(pk=purchase_order).first()
    if purchase_order is None:
        return None
    payable = Payable.objects.filter(purchase_order=purchase_order).first()
    if payable is None:
        return None

    received_value = Decimal('0')
    item_prices = {}
    for item in purchase_order.items.all():
        item_prices[item.id] = Decimal(item.unit_price)
        received_value += Decimal(item.unit_price) * Decimal(item.received_quantity)

    price_variance = Decimal('0')
    for line in InvoiceLine.objects.filter(
        invoice__purchase_order=purchase_order,
        invoice__is_return=False,
        invoice__doc_status__in=MATCHED_STATUSES,
        purchase_order_item__isnull=False,
    ):
        price_variance += line.net_amount - item_prices.get(
            line.purchase_order_item_id, Decimal('0'),
        ) * Decimal(line.quantity)
    return_net = Decimal('0')
    for line in InvoiceLine.objects.filter(
        invoice__purchase_order=purchase_order,
        invoice__is_return=True,
        invoice__doc_status__in=MATCHED_STATUSES,
    ):
        return_net += line.net_amount

    amount = (received_value + price_variance - return_net).quantize(
        MONEY, rounding=ROUND_HALF_UP,
    )
    if amount < 0:
        amount = Decimal('0')
    if payable.amount != amount:
        payable.amount = amount
        payable.save(update_fields=['amount', 'updated_at'])
        payable.refresh_status()
    return payable


# ---------------------------------------------------------------------------
# M3-3 采购退货（红字发票 + 可选库存退回）
# ---------------------------------------------------------------------------

def _returned_quantity(invoice, line):
    """原发票行已退货数量（按同 SKU 汇总已完成红字发票行）。"""
    from accounting.models import InvoiceLine

    total = InvoiceLine.objects.filter(
        invoice__return_of=invoice,
        invoice__doc_status__in=MATCHED_STATUSES,
        sku=line.sku,
    ).aggregate(total=Sum('quantity'))['total']
    return Decimal(total or 0)


@transaction.atomic
def create_purchase_return(invoice, *, items, operator=None, warehouse=None,
                           return_stock=True, doc_date=None, note='', partner_ref=''):
    """创建采购退货：红字采购发票（草稿）+ 可选供应商退货出库单。

    items: [{'line_id': 发票行 id, 'quantity': Decimal}]；库存退回要求整数基本单位。
    """
    from accounting.models import Invoice, InvoiceLine
    from warehouse.models import InOut

    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.direction != Invoice.Direction.PURCHASE:
        raise ValueError('只有采购发票可以退货')
    if invoice.is_return:
        raise ValueError('红字发票不能再退货')
    if invoice.doc_status not in MATCHED_STATUSES:
        raise ValueError('只有已完成/关闭的采购发票可以退货')
    if not items:
        raise ValueError('请提供退货明细')

    lines_by_id = {line.id: line for line in invoice.lines.select_related('sku', 'product')}
    normalized = []
    stock_lines = []
    for entry in items:
        line = lines_by_id.get(entry.get('line_id'))
        if line is None:
            raise ValueError(f'退货明细包含不属于本发票的行：{entry.get("line_id")}')
        quantity = _decimal(entry.get('quantity'))
        if quantity <= 0:
            raise ValueError('退货数量必须大于 0')
        returned = _returned_quantity(invoice, line)
        if returned + quantity > line.quantity:
            raise ValueError(
                f'{line.sku.code} 退货数量超出可退数（可退 {line.quantity - returned}，本次 {quantity}）'
            )
        if quantity != quantity.to_integral_value():
            raise ValueError(f'{line.sku.code} 的退货数量必须为整数（库存按基本单位整数入账）')
        normalized.append((line, quantity))
        stock_lines.append({'sku': line.sku, 'quantity': int(quantity)})

    if return_stock:
        from common_doc.engine import apply_action
        from warehouse.services_docs import create_inout

        if warehouse is None and invoice.purchase_order_id:
            warehouse = invoice.purchase_order.warehouse
        if warehouse is None:
            raise ValueError('库存退货必须指定仓库')
        inout = create_inout(
            io_type=InOut.Type.SUPPLIER_RETURN, doc_date=doc_date or timezone.localdate(),
            warehouse=warehouse, lines=stock_lines, operator=operator,
            partner=invoice.partner, source_doc=invoice.doc_no,
            description=f'采购退货 {invoice.doc_no}',
        )
        apply_action(inout, 'complete', operator=operator)

    red = Invoice.objects.create(
        doc_no=next_number('purchase_invoice'),
        direction=Invoice.Direction.PURCHASE,
        doc_date=doc_date or timezone.localdate(),
        schema=invoice.schema,
        currency=invoice.currency,
        conversion_rate=invoice.conversion_rate,
        partner=invoice.partner,
        partner_ref=partner_ref,
        payment_term=invoice.payment_term,
        purchase_order=invoice.purchase_order,
        is_return=True,
        return_of=invoice,
        description=note or f'采购退货 {invoice.doc_no}',
        created_by=operator,
        org=invoice.org,
    )
    for line, quantity in normalized:
        InvoiceLine.objects.create(
            invoice=red, line_no=len(red.lines.all()) + 1,
            product=line.product, sku=line.sku, description=line.description,
            quantity=quantity, unit_price=line.unit_price, tax_rate=line.tax_rate,
            tax=line.tax, purchase_order_item=line.purchase_order_item,
            inout_line=line.inout_line,
        )
    return red


# ---------------------------------------------------------------------------
# M3-3 批量发票
# ---------------------------------------------------------------------------

@transaction.atomic
def create_invoice_batch(invoices, *, operator=None, doc_date=None, description=''):
    """归集同供应商草稿采购发票为一批（过账由 complete 动作逐张执行）。"""
    from accounting.models import Invoice

    invoices = list(invoices)
    if not invoices:
        raise ValueError('批量发票至少需要一张采购发票')
    partners = {invoice.partner_id for invoice in invoices}
    if len(partners) != 1:
        raise ValueError('批量发票必须为同一供应商')
    for invoice in invoices:
        if invoice.direction != Invoice.Direction.PURCHASE:
            raise ValueError(f'{invoice.doc_no} 不是采购发票')
        if invoice.is_return:
            raise ValueError(f'{invoice.doc_no} 是红字发票，不能批量过账')
        if invoice.doc_status != DocStatus.DRAFTED:
            raise ValueError(f'{invoice.doc_no} 不是草稿状态')

    batch = InvoiceBatch.objects.create(
        doc_no=next_number('invoice_batch'),
        partner_id=partners.pop(),
        doc_date=doc_date or timezone.localdate(),
        description=description or '',
        total_amount=sum((invoice.total_amount for invoice in invoices), Decimal('0')),
        created_by=operator,
        **scope_kwargs(InvoiceBatch, operator),
    )
    InvoiceBatchLine.objects.bulk_create([
        InvoiceBatchLine(batch=batch, invoice=invoice, amount=invoice.total_amount)
        for invoice in invoices
    ])
    return batch
