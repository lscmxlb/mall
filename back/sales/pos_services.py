"""M3-5 POS 收银服务：开班 → 收银（出库/开票/收款）→ 班结现金抽屉。

Compiere 3.02 的 SubCheckout 是空壳，这里自研完整收银链路：
- 开班：终端级唯一营业班次，记录备用金；
- 收银：`InOut(sales_issue)` 出库并结转 COGS、`accounting.Invoice` 开票生成应收、
  `finance.Payment` 按支付方式收款并核销（现金进班次抽屉）；
- 在线收款（M4 补强）：带通道的支付行先登记为「待确认」，查单成功才落财务收款，
  通道调用见 `sales/pos_gateway.py`（复用 orders 侧支付插件链路）；
- 键位布局（M4 补强）：`PosKeyLayout`/`PosKey` 定义收银界面的按钮网格，
  终端绑定一套布局，`terminal_key_layout` 输出前端可直接渲染的按键清单；
- 班结：应有现金 = 备用金 + 现金收款，实点差异留痕；存在未确认的在线收款时拒绝班结。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from accounting.models import Invoice, InvoiceLine
from accounting.services import default_schema
from common_doc.doc_status import DocAction
from common_doc.engine import apply_action
from common_doc.models import Currency
from finance.models import Payment
from finance.services import create_payment
from partners.models import BusinessPartner
from pricing.services import PricingError, resolve_price
from products.models import Sku
from roles.data_scope import scope_kwargs
from warehouse.models import InOut
from warehouse.services_docs import create_inout

from . import pos_gateway
from .models import (
    PosKey, PosKeyLayout, PosOrder, PosOrderLine, PosPayment, PosShift, PosTerminal,
)

MONEY = Decimal('0.01')
PRICE = Decimal('0.000001')
CUSTOMER_TYPES = ('customer', 'both')
WALKIN_NAME = 'POS 散客'
# 更新终端时区分「不改键位布局」与「显式清空键位布局」
CLEAR = object()

_FINANCE_METHOD = {
    PosPayment.Method.CASH: Payment.Method.CASH,
    PosPayment.Method.CARD: Payment.Method.BANK,
    PosPayment.Method.WECHAT: Payment.Method.BANK,
    PosPayment.Method.ALIPAY: Payment.Method.BANK,
    PosPayment.Method.OTHER: Payment.Method.OTHER,
}


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _price(value):
    return Decimal(value).quantize(PRICE, rounding=ROUND_HALF_UP)


def _qty(value):
    return Decimal(value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)


def _default_currency():
    currency = Currency.objects.filter(is_base=True).first()
    if currency is None:
        currency = Currency.objects.filter(is_active=True).order_by('id').first()
    if currency is None:
        raise ValueError('未配置币种，请先维护币种主数据')
    return currency


def _validate_customer(partner):
    if partner is None:
        raise ValueError('POS 客户不能为空')
    if partner.type not in CUSTOMER_TYPES:
        raise ValueError('POS 客户必须为客户/既供又客类型')
    if not partner.is_active:
        raise ValueError('POS 客户已停用')


def walkin_customer():
    """默认散客（终端未指定客户时使用）。"""
    customer = (
        BusinessPartner.objects.filter(
            name=WALKIN_NAME, type__in=CUSTOMER_TYPES, is_active=True,
        ).order_by('id').first()
    )
    if customer is not None:
        return customer
    return BusinessPartner.objects.create(
        name=WALKIN_NAME, type=BusinessPartner.Type.CUSTOMER, is_active=True,
    )


def _normalize_lines(lines, *, terminal, customer, doc_date):
    """校验 POS 明细：整数基本单位；未给单价按终端价目表/销售价目表取价。"""
    if not lines:
        raise ValueError('POS 至少需要一条商品明细')
    seen = set()
    normalized = []
    for row in lines:
        sku = row.get('sku')
        if sku is None:
            raise ValueError('POS 明细必须指定 SKU')
        if sku.id in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.id)

        quantity = _qty(row.get('quantity') or 0)
        if quantity <= 0:
            raise ValueError('POS 数量必须大于 0')
        if quantity != quantity.to_integral_value():
            raise ValueError(f'{sku.code} POS 数量必须为整数基本单位（当前 {quantity}）')

        unit_price = row.get('unit_price')
        discount_percent = row.get('discount_percent')
        if unit_price is None:
            currency = terminal.currency or _default_currency()
            try:
                resolved = resolve_price(
                    sku, qty=quantity, partner=customer, on_date=doc_date,
                    currency=currency, price_list=terminal.price_list,
                )
            except PricingError as exc:
                raise ValueError(str(exc)) from exc
            # 基础价 + 折扣率分开保存，避免 final_price 二次打折
            unit_price = resolved['base_price']
            if discount_percent is None:
                discount_percent = resolved['discount_percent']
        unit_price = _price(unit_price)
        if unit_price < 0:
            raise ValueError('POS 单价不能为负')
        discount_percent = Decimal(discount_percent or 0)
        if discount_percent < 0 or discount_percent > 100:
            raise ValueError('折扣率必须在 0~100 之间')
        tax_rate = Decimal(row.get('tax_rate') or 0)
        if tax_rate < 0 or tax_rate >= 1:
            raise ValueError('税率必须在 [0, 1) 之间')

        gross = _money(quantity * unit_price)
        effective_price = _price(
            unit_price * (Decimal('1') - discount_percent / Decimal('100'))
        )
        # 与 InvoiceLine.net_amount 同口径（折后单价 × 数量后取整），确保收款合计
        # 与发票价税合计逐分一致，避免核销时出现尾差。
        net = _money(quantity * effective_price)
        tax = _money(net * tax_rate)
        normalized.append({
            'sku': sku,
            'quantity': quantity,
            'unit_price': unit_price,
            'discount_percent': discount_percent,
            'tax_rate': tax_rate,
            'description': row.get('description', '') or '',
            'gross_amount': gross,
            'net_amount': net,
            'tax_amount': tax,
            'effective_unit_price': effective_price,
        })
    return normalized


def _totals(items):
    gross = sum((item['gross_amount'] for item in items), Decimal('0'))
    net = sum((item['net_amount'] for item in items), Decimal('0'))
    tax = sum((item['tax_amount'] for item in items), Decimal('0'))
    return {
        'discount_amount': _money(gross - net),
        'subtotal': _money(net),
        'tax_amount': _money(tax),
        'total_amount': _money(net + tax),
    }


def _normalize_payments(payments, *, total):
    """校验支付明细：各方式金额合计须等于价税合计，现金可多收找零。

    带 `gateway` 的行是在线收款：只登记「待确认」行，不即时落财务账，
    由 `sync_online_payment` 查单成功后再落账；未带通道的行按线下即时收款处理。
    返回 (收款行, 承诺合计, 找零合计, 即时已收合计)。
    """
    if not payments:
        raise ValueError('POS 至少需要一种支付方式')
    prepared = []
    paid = Decimal('0')
    change = Decimal('0')
    settled_total = Decimal('0')
    for row in payments:
        method = row.get('method')
        if method not in PosPayment.Method.values:
            raise ValueError(f'不支持的 POS 支付方式：{method}')
        gateway = (row.get('gateway') or '').strip()
        if gateway:
            expected = pos_gateway.gateway_for_method(method)
            if not expected:
                raise ValueError(f'{PosPayment.Method(method).label}不支持在线收款通道')
            if gateway != expected:
                raise ValueError(
                    f'{PosPayment.Method(method).label}应对应通道 {expected}，收到 {gateway}'
                )
        amount = _money(row.get('amount') or 0)
        if amount <= 0:
            raise ValueError('POS 支付金额必须大于 0')
        tendered = row.get('tendered')
        if tendered in (None, ''):
            tendered = amount
        else:
            tendered = _money(tendered)
        if tendered < amount:
            raise ValueError('实收/付款额不能小于应收金额')
        row_change = _money(tendered - amount)
        if gateway and row_change > 0:
            raise ValueError('在线收款不能找零')
        if method != PosPayment.Method.CASH and row_change > 0:
            raise ValueError('仅现金支付支持找零')
        prepared.append({
            'method': method,
            'gateway': gateway,
            'amount': amount,
            'tendered': tendered,
            'change': row_change,
            'reference': row.get('reference', '') or '',
        })
        paid += amount
        change += row_change
        if not gateway:
            settled_total += amount
    if paid != _money(total):
        raise ValueError(f'支付合计 {paid} 与应收 {_money(total)} 不一致')
    return prepared, _money(paid), _money(change), _money(settled_total)


# ---------------------------------------------------------------------------
# 终端
# ---------------------------------------------------------------------------

@transaction.atomic
def create_terminal(*, name, warehouse, operator=None, code='', price_list=None,
                    customer=None, currency=None, key_layout=None, is_active=True, note=''):
    if not name:
        raise ValueError('终端名称不能为空')
    if code and PosTerminal.objects.filter(code=code).exists():
        raise ValueError(f'终端编码已存在：{code}')
    terminal = PosTerminal.objects.create(
        code=code or '', name=name, warehouse=warehouse, price_list=price_list,
        customer=customer, currency=currency, key_layout=key_layout, is_active=is_active,
        note=note or '', created_by=operator,
    )
    return terminal


@transaction.atomic
def update_terminal(terminal, *, name=None, warehouse=None, code=None, price_list=None,
                    customer=None, currency=None, key_layout=None,
                    is_active=None, note=None):
    terminal = PosTerminal.objects.select_for_update().get(pk=terminal.pk)
    if code is not None and code != terminal.code:
        if PosTerminal.objects.filter(code=code).exclude(pk=terminal.pk).exists():
            raise ValueError(f'终端编码已存在：{code}')
        terminal.code = code
    if name is not None:
        terminal.name = name
    for field, value in (
        ('warehouse', warehouse), ('price_list', price_list),
        ('customer', customer), ('currency', currency),
    ):
        if value is not None:
            setattr(terminal, field, value)
    if key_layout is not None:
        # 允许显式清空（传 PosKeyLayout 对象或 False 之外的哨兵由视图层处理）
        terminal.key_layout = None if key_layout is CLEAR else key_layout
    if is_active is not None:
        terminal.is_active = is_active
    if note is not None:
        terminal.note = note
    terminal.save()
    return terminal


@transaction.atomic
def delete_terminal(terminal):
    terminal = PosTerminal.objects.select_for_update().get(pk=terminal.pk)
    if terminal.shifts.exists():
        raise ValueError('终端已有班次记录，不能删除（可停用）')
    terminal.delete()


# ---------------------------------------------------------------------------
# 班次
# ---------------------------------------------------------------------------

def _open_shift_for(terminal):
    return PosShift.objects.filter(
        terminal=terminal, status=PosShift.Status.OPEN,
    ).select_for_update().first()


@transaction.atomic
def open_shift(*, terminal, operator=None, opening_cash=0, note=''):
    terminal = PosTerminal.objects.select_for_update().get(pk=terminal.pk)
    if not terminal.is_active:
        raise ValueError('POS 终端已停用')
    opening_cash = _money(opening_cash)
    if opening_cash < 0:
        raise ValueError('备用金不能为负数')
    if _open_shift_for(terminal) is not None:
        raise ValueError('该终端已有未班结的班次，请先班结')
    shift = PosShift.objects.create(
        terminal=terminal,
        status=PosShift.Status.OPEN,
        opened_by=operator,
        opened_at=timezone.now(),
        opening_cash=opening_cash,
        note=note or '',
        **scope_kwargs(PosShift, operator),
    )
    return shift


def shift_summary(shift):
    """班次汇总：销售笔数/金额、现金与非现金收款、应有现金与差异。

    只统计**已确认**收款（`status=paid`）；在线收款的待确认行单独汇总在
    `pending_total`/`pending_count`，班结前必须先查单或撤销。
    """
    orders = shift.pos_orders.filter(status=PosOrder.Status.COMPLETED)
    sales_count = orders.count()
    sales_total = orders.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    payments = PosPayment.objects.filter(order__in=orders)
    settled = payments.filter(status=PosPayment.Status.PAID)
    pending = payments.filter(status=PosPayment.Status.PENDING)
    cash_total = (
        settled.filter(method=PosPayment.Method.CASH).aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )
    non_cash_total = (
        settled.exclude(method=PosPayment.Method.CASH).aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )
    pending_total = pending.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    expected_cash = _money(shift.opening_cash + cash_total)
    summary = {
        'shift_id': shift.id,
        'code': shift.code,
        'status': shift.status,
        'opening_cash': _money(shift.opening_cash),
        'sales_count': sales_count,
        'sales_total': _money(sales_total),
        'cash_total': _money(cash_total),
        'non_cash_total': _money(non_cash_total),
        'pending_total': _money(pending_total),
        'pending_count': pending.count(),
        'expected_cash': expected_cash,
        'counted_cash': _money(shift.counted_cash),
        'cash_difference': _money(shift.cash_difference),
    }
    if shift.status == PosShift.Status.CLOSED:
        summary['expected_cash'] = _money(shift.expected_cash)
    else:
        summary['counted_cash'] = None
        summary['cash_difference'] = None
    return summary


@transaction.atomic
def close_shift(shift, *, counted_cash, operator=None, note=''):
    shift = PosShift.objects.select_for_update().get(pk=shift.pk)
    if shift.status != PosShift.Status.OPEN:
        raise ValueError('该班次已班结')
    counted_cash = _money(counted_cash)
    if counted_cash < 0:
        raise ValueError('实点现金不能为负数')
    summary = shift_summary(shift)
    if summary['pending_count']:
        raise ValueError(
            f"本班次还有 {summary['pending_count']} 笔在线收款未确认"
            f"（合计 {summary['pending_total']}），请先查单落账或撤销再班结"
        )
    expected_cash = summary['expected_cash']
    shift.status = PosShift.Status.CLOSED
    shift.closed_by = operator
    shift.closed_at = timezone.now()
    shift.expected_cash = expected_cash
    shift.counted_cash = counted_cash
    shift.cash_difference = _money(counted_cash - expected_cash)
    shift.sales_count = summary['sales_count']
    shift.sales_total = summary['sales_total']
    shift.cash_total = summary['cash_total']
    shift.non_cash_total = summary['non_cash_total']
    if note:
        shift.note = note
    shift.save(update_fields=[
        'status', 'closed_by', 'closed_at', 'expected_cash', 'counted_cash',
        'cash_difference', 'sales_count', 'sales_total', 'cash_total',
        'non_cash_total', 'note', 'updated_at',
    ])
    return shift


# ---------------------------------------------------------------------------
# 收银
# ---------------------------------------------------------------------------

@transaction.atomic
def checkout(*, terminal, lines, payments, operator=None, shift=None, customer=None,
             doc_date=None, conversion_rate=Decimal('1'), note='',
             tenant=None, notify_base='', client_ip=''):
    """完成一笔 POS 销售：出库 → 开票 → 按支付方式收款核销。

    在线收款行（带 `gateway`）只登记为待确认并向下调通道下单，返回的唤起参数落在
    `PosPayment.pay_params`；财务收款单与应收核销等到 `sync_online_payment` 查单成功后
    才生成。下单失败整笔回滚，不会留下已出库未收款的半状态。
    """
    terminal = PosTerminal.objects.select_for_update().get(pk=terminal.pk)
    if not terminal.is_active:
        raise ValueError('POS 终端已停用')
    if shift is not None:
        shift = PosShift.objects.select_for_update().get(pk=shift.pk)
    else:
        shift = _open_shift_for(terminal)
    if shift is None:
        raise ValueError('请先开班再收银')
    if shift.status != PosShift.Status.OPEN:
        raise ValueError('该班次已班结，不能继续收银')
    if shift.terminal_id != terminal.pk:
        raise ValueError('班次与收银终端不一致')

    customer = customer or terminal.customer or walkin_customer()
    _validate_customer(customer)

    doc_date = doc_date or timezone.localdate()
    currency = terminal.currency or _default_currency()
    conversion_rate = Decimal(conversion_rate or 1)
    if conversion_rate <= 0:
        raise ValueError('折算汇率必须大于 0')

    items = _normalize_lines(
        lines, terminal=terminal, customer=customer, doc_date=doc_date,
    )
    totals = _totals(items)
    prepared_payments, promised_total, change_amount, settled_total = _normalize_payments(
        payments, total=totals['total_amount'],
    )
    if tenant is None and any(row['gateway'] for row in prepared_payments):
        raise ValueError('在线收款需要租户上下文（请通过租户域名访问收银台）')

    order = PosOrder.objects.create(
        shift=shift,
        terminal=terminal,
        customer=customer,
        doc_date=doc_date,
        status=PosOrder.Status.COMPLETED,
        currency=currency,
        conversion_rate=conversion_rate,
        subtotal=totals['subtotal'],
        discount_amount=totals['discount_amount'],
        tax_amount=totals['tax_amount'],
        total_amount=totals['total_amount'],
        paid_amount=settled_total,
        change_amount=change_amount,
        cashier=operator,
        note=note or '',
        **scope_kwargs(PosOrder, operator),
    )
    for index, item in enumerate(items, start=1):
        PosOrderLine.objects.create(
            order=order, line_no=index, sku=item['sku'],
            quantity=item['quantity'], unit_price=item['unit_price'],
            discount_percent=item['discount_percent'], tax_rate=item['tax_rate'],
            description=item['description'],
        )

    delivery = create_inout(
        io_type=InOut.Type.SALES_ISSUE,
        doc_date=doc_date,
        warehouse=terminal.warehouse,
        lines=[
            {
                'sku': item['sku'],
                'quantity': int(item['quantity']),
                'description': f'POS {order.code}',
            }
            for item in items
        ],
        operator=operator,
        partner=customer,
        source_doc=order.code,
        description=f'POS 销售出库 {order.code}',
    )
    apply_action(delivery, DocAction.COMPLETE, operator=operator)
    delivery.refresh_from_db()

    schema = default_schema()
    invoice = Invoice.objects.create(
        doc_no=_next_sales_invoice_no(),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date,
        schema=schema,
        currency=currency,
        conversion_rate=conversion_rate,
        partner=customer,
        description=f'POS {order.code}',
        created_by=operator,
        org=order.org,
    )
    for index, item in enumerate(items, start=1):
        InvoiceLine.objects.create(
            invoice=invoice, line_no=index,
            product=item['sku'].product, sku=item['sku'],
            quantity=item['quantity'], unit_price=item['effective_unit_price'],
            tax_rate=item['tax_rate'],
            description=item['description'] or item['sku'].code,
        )
    apply_action(invoice, DocAction.COMPLETE, operator=operator)
    invoice.refresh_from_db()
    receivable = getattr(invoice, 'receivable', None)
    if receivable is None:
        raise ValueError('POS 开票后未生成应收账款')

    for index, row in enumerate(prepared_payments, start=1):
        if row['gateway']:
            pos_payment = PosPayment.objects.create(
                order=order, method=row['method'], amount=row['amount'],
                tendered=row['tendered'], change=Decimal('0'),
                status=PosPayment.Status.PENDING, gateway=row['gateway'],
                out_trade_no=f'{order.code}-{index:02d}'[:64],
                reference=row['reference'],
            )
            notify_url = (
                f'{notify_base.rstrip("/")}/api/service-plugins/callback/'
                f'{row["gateway"]}/'
                if notify_base else ''
            )
            result = pos_gateway.begin_payment(
                pos_payment, tenant=tenant, notify_url=notify_url, client_ip=client_ip,
            )
            pos_payment.pay_params = result.get('pay_params') or {}
            pos_payment.transaction_id = result.get('transaction_id') or ''
            pos_payment.save(update_fields=['pay_params', 'transaction_id'])
            continue
        payment = create_payment(
            direction=Payment.Direction.RECEIVE,
            partner=customer,
            amount=row['amount'],
            method=_FINANCE_METHOD[row['method']],
            doc_date=doc_date,
            operator=operator,
            schema=schema,
            currency=currency,
            conversion_rate=conversion_rate,
            reference=row['reference'],
            note=f'POS {order.code} {PosPayment.Method(row["method"]).label}',
            allocations=[{'receivable': receivable, 'amount': row['amount']}],
            auto_complete=True,
        )
        PosPayment.objects.create(
            order=order, method=row['method'], amount=row['amount'],
            tendered=row['tendered'], change=row['change'],
            reference=row['reference'], finance_payment=payment,
        )

    order.inout = delivery
    order.invoice = invoice
    order.save(update_fields=['inout', 'invoice', 'updated_at'])
    return order


# ---------------------------------------------------------------------------
# 在线收款（带通道的待确认行 → 查单 → 落财务收款）
# ---------------------------------------------------------------------------

def _order_receivable(order):
    invoice = order.invoice
    if invoice is None:
        raise ValueError('POS 销售单未关联发票，无法落账')
    receivable = getattr(invoice, 'receivable', None)
    if receivable is None:
        raise ValueError('POS 销售单未生成应收，无法落账')
    return receivable


@transaction.atomic
def settle_online_payment(pos_payment, *, tenant=None, operator=None):
    """查单并在已支付时落财务收款/核销应收；未支付只回状态不落账。

    幂等：已确认的收款行直接返回（`already=True`），重复轮询不会重复建收款单。
    通道金额与登记金额不一致时拒绝落账（`pos_gateway.query_payment` 已校验）。
    """
    row = (
        PosPayment.objects.select_for_update(of=('self',))
        .select_related('order__invoice', 'order__customer')
        .get(pk=pos_payment.pk)
    )
    if not row.gateway:
        raise ValueError('该收款行不是在线收款，无需查单')
    if row.status == PosPayment.Status.PAID:
        return row, {'paid': True, 'already': True, 'trade_state': 'SUCCESS'}
    if row.status != PosPayment.Status.PENDING:
        raise ValueError(f'当前收款状态（{row.get_status_display()}）不能查单')

    result = pos_gateway.query_payment(row, tenant=tenant)
    if not result['paid']:
        if result.get('transaction_id'):
            row.transaction_id = result['transaction_id']
            row.save(update_fields=['transaction_id'])
        return row, {
            'paid': False, 'already': False,
            'trade_state': result.get('trade_state', ''),
        }

    order = PosOrder.objects.select_for_update().get(pk=row.order_id)
    receivable = _order_receivable(order)
    payment = create_payment(
        direction=Payment.Direction.RECEIVE,
        partner=order.customer,
        amount=row.amount,
        method=_FINANCE_METHOD[row.method],
        doc_date=order.doc_date,
        operator=operator,
        schema=default_schema(),
        currency=order.currency,
        conversion_rate=order.conversion_rate,
        reference=row.reference or result.get('transaction_id') or row.out_trade_no,
        note=f'POS {order.code} 在线收款 {row.get_method_display()}',
        allocations=[{'receivable': receivable, 'amount': row.amount}],
        auto_complete=True,
    )
    row.finance_payment = payment
    row.status = PosPayment.Status.PAID
    row.transaction_id = result.get('transaction_id') or row.transaction_id
    row.settled_at = timezone.now()
    row.save(update_fields=[
        'finance_payment', 'status', 'transaction_id', 'settled_at',
    ])
    order.paid_amount = _money((order.paid_amount or 0) + row.amount)
    order.save(update_fields=['paid_amount', 'updated_at'])
    return row, {
        'paid': True, 'already': False,
        'trade_state': result.get('trade_state', 'SUCCESS'),
    }


@transaction.atomic
def cancel_online_payment(pos_payment, *, operator=None, reason=''):
    """撤销待确认的在线收款行；应收保持未收（客户欠款），不影响已出库/开票。"""
    row = PosPayment.objects.select_for_update().get(pk=pos_payment.pk)
    if not row.gateway:
        raise ValueError('该收款行不是在线收款，无需撤销')
    if row.status == PosPayment.Status.CANCELLED:
        return row
    if row.status != PosPayment.Status.PENDING:
        raise ValueError(f'当前收款状态（{row.get_status_display()}）不能撤销')
    row.status = PosPayment.Status.CANCELLED
    row.reference = (f'{row.reference} 撤销：{reason}' if reason else row.reference)[:100]
    row.save(update_fields=['status', 'reference'])
    return row


def sync_order_online_payments(order, *, tenant=None, operator=None):
    """批量查单该 POS 单的待确认收款行（前端轮询用），单行失败不影响其他行。"""
    results = []
    pending = order.payments.filter(
        status=PosPayment.Status.PENDING,
    ).exclude(gateway='').order_by('id')
    for row in pending:
        try:
            row, result = settle_online_payment(row, tenant=tenant, operator=operator)
        except ValueError as exc:
            results.append({
                'payment': row.id, 'paid': False, 'error': str(exc),
            })
            continue
        results.append({
            'payment': row.id, 'paid': result['paid'],
            'already': result['already'], 'trade_state': result.get('trade_state', ''),
            'status': row.status,
        })
    order.refresh_from_db(fields=['paid_amount'])
    return {
        'results': results,
        'pending_count': order.payments.filter(status=PosPayment.Status.PENDING).count(),
        'paid_amount': _money(order.paid_amount),
    }


# ---------------------------------------------------------------------------
# 键位布局（对标 C_POSKeyLayout / C_POSKey）
# ---------------------------------------------------------------------------

def _key_sku(row):
    from products.models import Sku as _Sku

    sku = row.get('sku')
    if sku is not None:
        return sku
    sku_id = row.get('sku_id')
    if sku_id:
        sku = _Sku.objects.filter(pk=sku_id).first()
        if sku is None:
            raise ValueError(f'SKU 不存在：{sku_id}')
        return sku
    return None


def _key_layout_target(row):
    layout = row.get('target_layout')
    if layout is not None:
        return layout
    layout_id = row.get('target_layout_id')
    if layout_id:
        layout = PosKeyLayout.objects.filter(pk=layout_id).first()
        if layout is None:
            raise ValueError(f'跳转布局不存在：{layout_id}')
        return layout
    return None


def _key_default_name(row):
    action = row.get('action') or PosKey.Action.PRODUCT
    if action == PosKey.Action.PRODUCT:
        sku = _key_sku(row)
        if sku is not None and sku.product is not None:
            return sku.product.title or sku.code
        return '商品'
    if action == PosKey.Action.PAYMENT:
        method = row.get('payment_method') or ''
        labels = dict(PosPayment.Method.choices)
        return labels.get(method, '支付')
    labels = dict(PosKey.Action.choices)
    return labels.get(action, action)


def _validate_key(row, *, columns, index):
    action = row.get('action') or PosKey.Action.PRODUCT
    if action not in PosKey.Action.values:
        raise ValueError(f'不支持的按键动作：{action}')
    sku = _key_sku(row)
    payment_method = (row.get('payment_method') or '').strip()
    value = str(row.get('value') or '').strip()
    target = _key_layout_target(row)
    if action == PosKey.Action.PRODUCT and sku is None:
        raise ValueError('商品键必须选择 SKU')
    if action == PosKey.Action.PAYMENT:
        if payment_method not in PosPayment.Method.values:
            raise ValueError('支付键必须选择有效支付方式')
    if action == PosKey.Action.DISCOUNT:
        try:
            percent = Decimal(value)
        except Exception as exc:
            raise ValueError('折扣键的按钮值必须是折后百分比（如 90）') from exc
        if not (0 < percent <= 100):
            raise ValueError('折扣键百分比应在 (0, 100] 之间')
    if action == PosKey.Action.QUANTITY:
        try:
            step = Decimal(value)
        except Exception as exc:
            raise ValueError('数量键的按钮值必须是数字步长') from exc
        if step == 0:
            raise ValueError('数量键步长不能为 0')
    if action == PosKey.Action.NAVIGATE and target is None:
        raise ValueError('切换布局键必须指定目标布局')
    span = int(row.get('span') or 1)
    if span < 1 or span > columns:
        raise ValueError(f'占列数应在 1~{columns} 之间')
    quantity = row.get('quantity', 1)
    if quantity is None:
        quantity = 1
    seq = row.get('seq') or index
    return {
        'seq': int(seq),
        'name': (row.get('name') or _key_default_name({**row, 'action': action}))[:100],
        'action': action,
        'sku': sku,
        'payment_method': payment_method if action == PosKey.Action.PAYMENT else '',
        'quantity': quantity,
        'value': value,
        'target_layout': target,
        'span': span,
        'shortcut': (row.get('shortcut') or '')[:20],
        'is_active': bool(row.get('is_active', True)),
        'note': (row.get('note') or '')[:300],
    }


def _replace_keys(layout, keys):
    """整体重建布局按键：按数组顺序落 seq，校验通过后先删后建（编辑器提交口径）。"""
    prepared = [
        _validate_key(row, columns=layout.columns, index=index)
        for index, row in enumerate(keys or [], start=1)
    ]
    seqs = [row['seq'] for row in prepared]
    if len(seqs) != len(set(seqs)):
        raise ValueError('按键位置（seq）不能重复')
    layout.keys.all().delete()
    for row in prepared:
        PosKey.objects.create(layout=layout, **row)


@transaction.atomic
def create_key_layout(*, name, columns=5, is_default=False, is_active=True,
                      note='', keys=None, operator=None):
    if not (name or '').strip():
        raise ValueError('布局名称不能为空')
    columns = int(columns or 5)
    if columns < 1 or columns > 12:
        raise ValueError('网格列数应在 1~12 之间')
    if is_default:
        PosKeyLayout.objects.filter(is_default=True).update(is_default=False)
    layout = PosKeyLayout.objects.create(
        name=name.strip(), columns=columns, is_default=bool(is_default),
        is_active=is_active, note=note or '', created_by=operator,
    )
    if keys is not None:
        _replace_keys(layout, keys)
    return layout


@transaction.atomic
def update_key_layout(layout, *, name=None, columns=None, is_default=None,
                      is_active=None, note=None, keys=None):
    layout = PosKeyLayout.objects.select_for_update().get(pk=layout.pk)
    if name is not None:
        if not name.strip():
            raise ValueError('布局名称不能为空')
        layout.name = name.strip()
    if columns is not None:
        columns = int(columns)
        if columns < 1 or columns > 12:
            raise ValueError('网格列数应在 1~12 之间')
        layout.columns = columns
    if is_default is not None:
        if is_default:
            PosKeyLayout.objects.filter(is_default=True).exclude(pk=layout.pk).update(
                is_default=False,
            )
        layout.is_default = bool(is_default)
    if is_active is not None:
        layout.is_active = is_active
    if note is not None:
        layout.note = note[:300]
    layout.save()
    if keys is not None:
        _replace_keys(layout, keys)
    return layout


@transaction.atomic
def delete_key_layout(layout):
    layout = PosKeyLayout.objects.select_for_update().get(pk=layout.pk)
    if layout.terminals.exists():
        raise ValueError('该布局已被收银终端使用，不能删除')
    if layout.incoming_keys.exists():
        raise ValueError('该布局被其他布局的切换键引用，不能删除')
    layout.delete()


def _key_payload(key):
    sku = key.sku
    return {
        'id': key.id,
        'seq': key.seq,
        'name': key.name,
        'action': key.action,
        'action_display': key.get_action_display(),
        'sku': sku.id if sku else None,
        'sku_code': sku.code if sku else '',
        'product_title': sku.product.title if sku and sku.product else '',
        'sku_price': str(sku.price) if sku else '',
        'payment_method': key.payment_method,
        'quantity': str(key.quantity),
        'value': key.value,
        'target_layout': key.target_layout_id,
        'target_layout_code': (
            key.target_layout.code if key.target_layout else ''
        ),
        'span': key.span,
        'shortcut': key.shortcut,
        'is_active': key.is_active,
        'note': key.note,
    }


def layout_payload(layout, *, with_keys=True):
    return {
        'id': layout.id,
        'code': layout.code,
        'name': layout.name,
        'columns': layout.columns,
        'is_default': layout.is_default,
        'is_active': layout.is_active,
        'note': layout.note,
        'keys': (
            [_key_payload(key) for key in layout.keys.select_related(
                'sku__product', 'target_layout',
            ).filter(is_active=True).order_by('seq', 'id')]
            if with_keys else []
        ),
    }


def terminal_key_layout(terminal):
    """终端当前生效的按键网格：绑定的布局优先，否则全局默认；停用/无布局回空。"""
    layout = (
        terminal.key_layout
        or PosKeyLayout.objects.filter(is_default=True, is_active=True).first()
    )
    if layout is None or not layout.is_active:
        return {
            'layout': None, 'columns': 5, 'keys': [],
            'fallback': False,
        }
    return {
        'layout': layout_payload(layout, with_keys=False),
        'columns': layout.columns,
        'keys': layout_payload(layout)['keys'],
        'fallback': terminal.key_layout_id is None,
    }



def _next_sales_invoice_no():
    from core.services import next_number
    return next_number('sales_invoice')


def receipt_text(order):
    """POS 小票文本（80mm 小票机可直接打印）。"""
    order = PosOrder.objects.select_related(
        'terminal', 'customer', 'cashier',
    ).prefetch_related('lines__sku__product', 'payments').get(pk=order.pk)
    out = [
        order.terminal.name,
        f'小票号：{order.code}',
        f'销售日期：{order.doc_date}',
        f'收银员：{order.cashier.username if order.cashier else ""}',
        f'客户：{order.customer.name}',
        '-' * 40,
    ]
    for line in order.lines.all():
        title = line.sku.product.title or line.sku.code
        out.append(title)
        out.append(
            f'  {line.quantity} x {line.effective_unit_price}'
            f'  {line.amount}'
        )
    out.append('-' * 40)
    out.append(f'折后金额：{order.subtotal}')
    out.append(f'折扣金额：{order.discount_amount}')
    out.append(f'税额：{order.tax_amount}')
    out.append(f'合计：{order.total_amount}')
    out.append('-' * 40)
    pending_total = Decimal('0')
    for payment in order.payments.all():
        if payment.status == PosPayment.Status.PENDING:
            pending_total += payment.amount
            out.append(f'{payment.get_method_display()}：{payment.amount}（待确认）')
            continue
        out.append(f'{payment.get_method_display()}：{payment.amount}')
        if payment.change:
            out.append(f'  实收 {payment.tendered}  找零 {payment.change}')
    out.append(f'实收合计：{order.paid_amount}')
    if pending_total:
        out.append(f'在线待确认：{_money(pending_total)}')
    out.append(f'找零：{order.change_amount}')
    out.append('-' * 40)
    out.append('谢谢惠顾，欢迎再次光临！')
    return '\n'.join(out)
