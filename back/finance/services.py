"""应收应付 / 收付款 / 核销服务层（spec §5.5）。

采购收货计提应付沿用 D9 口径；应收由销售发票过账生成；收付款统一走
`Payment`（收/付/预收/预付），核销明细写 `PaymentAllocate`，余额回写
Receivable/Payable；无资金往来的单据对冲走手工 `Allocation`。
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounting.services import default_schema
from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from core.services import next_number
from roles.services import user_org_id

from .models import (
    Allocation,
    AllocationLine,
    Cash,
    CashLine,
    Payable,
    Payment,
    PaymentAllocate,
    Receivable,
    validate_allocation,
    validate_payment,
)

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY)


@transaction.atomic
def accrue_payable(purchase_order, amount, operator=None):
    """采购收货计提应付：首收创建（D20 取号、按账期算到期日），续收累加金额。"""
    if amount is None or amount <= 0:
        raise ValueError('计提金额必须为正数')

    payable = Payable.objects.select_for_update().filter(purchase_order=purchase_order).first()
    if payable is None:
        credit_days = purchase_order.partner.credit_days or 0
        payable = Payable.objects.create(
            code=next_number('payable'),
            partner=purchase_order.partner,
            purchase_order=purchase_order,
            amount=0,
            due_date=purchase_order.order_date + timedelta(days=credit_days),
            note=f'采购收货计提 {purchase_order.code}',
        )
    payable.amount += amount
    payable.save(update_fields=['amount', 'updated_at'])
    payable.refresh_status()
    return payable


@transaction.atomic
def ensure_receivable(invoice):
    """销售发票过账后生成应收（幂等）；红字销售发票冲减原应收/生成退款应付。"""
    from accounting.models import Invoice

    if invoice.direction != Invoice.Direction.SALES:
        return None
    if invoice.is_return:
        return apply_sales_return(invoice)
    receivable = Receivable.objects.select_for_update().filter(sales_invoice=invoice).first()
    if receivable is not None:
        return receivable
    credit_days = invoice.payment_term.net_days if invoice.payment_term_id else (
        invoice.partner.credit_days or 0
    )
    return Receivable.objects.create(
        code=next_number('receivable'),
        partner=invoice.partner,
        sales_invoice=invoice,
        amount=invoice.total_amount,
        currency=invoice.currency,
        conversion_rate=invoice.conversion_rate or 1,
        due_date=invoice.doc_date + timedelta(days=credit_days) if credit_days else None,
        note=f'销售发票 {invoice.doc_no}',
        org=invoice.org,
        created_by=invoice.created_by,
    )


@transaction.atomic
def apply_sales_return(invoice):
    """红字销售发票过账：冲减原发票未收应收，余下部分转客户退款应付（幂等）。

    - 原发票应收仍在 → 先冲减未收部分（最多到已收金额），避免出现负应收；
    - 若退货金额超过未收部分（如货款已收清）→ 差额生成供应商=客户的应付，
      后续按普通付款登记退款；反向冲销红字发票时回补应收并删除未付款的退款应付。
    """
    from accounting.models import Invoice

    if not invoice.is_return:
        raise ValueError('只有红字销售发票可以冲减应收')
    if invoice.return_of_id is None:
        raise ValueError('红字销售发票缺少原发票')
    existing = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if existing.return_ar_adjusted or existing.refund_payable_id:
        return existing.refund_payable

    total = _money(invoice.total_amount)
    applied = Decimal('0')
    original = invoice.return_of
    receivable = Receivable.objects.select_for_update().filter(sales_invoice=original).first()
    if receivable is not None:
        available = max(receivable.amount - receivable.received_amount, Decimal('0'))
        applied = min(total, _money(available))
        if applied > 0:
            remaining = _money(receivable.amount - applied)
            if remaining == 0 and receivable.received_amount == 0:
                # 全额退货且未收款：应收清零后不再保留空单
                receivable.delete()
            else:
                receivable.amount = remaining
                receivable.save(update_fields=['amount', 'updated_at'])
                receivable.refresh_status()
    payable = None
    leftover = _money(total - applied)
    if leftover > 0:
        payable = Payable.objects.create(
            code=next_number('payable'),
            partner=invoice.partner,
            amount=leftover,
            currency=invoice.currency,
            conversion_rate=invoice.conversion_rate or 1,
            due_date=invoice.doc_date,
            note=f'销售退货退款 {invoice.doc_no}（原发票 {original.doc_no}）',
        )
    invoice.return_ar_adjusted = applied
    invoice.refund_payable = payable
    invoice.save(update_fields=['return_ar_adjusted', 'refund_payable', 'updated_at'])
    return payable


@transaction.atomic
def revert_sales_return(invoice):
    """冲销红字销售发票：回补原应收；退款应付未付款可删除，已付款则拒绝。"""
    from accounting.models import Invoice

    if not invoice.is_return:
        return None
    existing = Invoice.objects.select_for_update().get(pk=invoice.pk)
    receivable = Receivable.objects.select_for_update().filter(
        sales_invoice_id=existing.return_of_id,
    ).first()
    if existing.return_ar_adjusted:
        if receivable is None:
            original = existing.return_of
            receivable = Receivable.objects.create(
                code=next_number('receivable'),
                partner=original.partner,
                sales_invoice=original,
                amount=existing.return_ar_adjusted,
                currency=original.currency,
                conversion_rate=original.conversion_rate or 1,
                note=f'红字发票 {existing.doc_no} 冲销回补',
                org=original.org,
                created_by=original.created_by,
            )
        else:
            receivable.amount = _money(receivable.amount + existing.return_ar_adjusted)
            receivable.save(update_fields=['amount', 'updated_at'])
            receivable.refresh_status()
    payable = existing.refund_payable
    if payable is not None:
        if payable.paid_amount > 0 or payable.payment_allocations.exists():
            raise ValueError('退货退款应付已付款，不能冲销红字发票')
        payable.delete()
    existing.return_ar_adjusted = Decimal('0')
    existing.refund_payable = None
    existing.save(update_fields=['return_ar_adjusted', 'refund_payable', 'updated_at'])
    return True


@transaction.atomic
def remove_receivable(invoice):
    """发票冲销：未核销的应收随发票一起作废；已有收付款核销则拒绝。"""
    if invoice.is_return:
        return revert_sales_return(invoice)
    receivable = Receivable.objects.select_for_update().filter(sales_invoice=invoice).first()
    if receivable is None:
        return None
    if receivable.payment_allocations.exists() or receivable.allocation_lines.exists():
        raise ValueError('该发票应收已核销，不能冲销发票')
    receivable.delete()
    return True


def _resolve_payment_currency(schema, currency, conversion_rate):
    currency = currency or schema.currency
    if currency.pk == schema.currency_id:
        return currency, Decimal('1')
    rate = Decimal(conversion_rate or 0)
    if rate <= 0:
        raise ValueError('外币收付款必须填写大于 0 的折算汇率')
    return currency, rate


def _check_target_currency(payment, target):
    target_currency = target.currency or payment.schema.currency
    if target_currency.pk != payment.currency_id:
        raise ValueError('收付款币种与核销单据不一致')
    target_rate = Decimal(target.conversion_rate or 1)
    if target_rate != Decimal(payment.conversion_rate or 1):
        raise ValueError('收付款汇率与核销单据不一致，请先做汇兑调整')


@transaction.atomic
def create_payment(*, direction, partner, amount, method='bank', doc_date=None, operator=None,
                   schema=None, currency=None, conversion_rate=None, reference='', note='',
                   bank_account=None, allocations=(), fund=None, auto_complete=True):
    """登记收付款（默认同步过账）：核销行可为空（预收/预付）。"""
    amount = _money(amount)
    if amount <= 0:
        raise ValueError('收付款金额必须大于 0')
    if direction not in Payment.Direction.values:
        raise ValueError('收付款方向不正确')

    schema = schema or default_schema()
    currency, rate = _resolve_payment_currency(schema, currency, conversion_rate)
    doc_date = doc_date or timezone.localdate()

    if bank_account is not None:
        if not bank_account.is_active:
            raise ValueError('银行账户已停用')
        if bank_account.currency_id != currency.pk:
            raise ValueError('银行账户币种与收付款币种不一致')

    payment = Payment.objects.create(
        doc_no=next_number('payment'),
        direction=direction,
        doc_date=doc_date,
        schema=schema,
        currency=currency,
        conversion_rate=rate,
        partner=partner,
        amount=amount,
        method=method or Payment.Method.BANK,
        bank_account=bank_account,
        fund=fund,
        reference=reference or '',
        note=note or '',
        org_id=user_org_id(operator),
        created_by=operator,
    )

    applied = Decimal('0')
    for spec in allocations or ():
        applied += _create_allocation_row(payment, spec)

    if applied > amount:
        raise ValueError(f'核销金额合计 {applied} 超出收付款金额 {amount}')

    if auto_complete:
        payment = apply_action(payment, DocAction.COMPLETE, operator=operator)
    return payment


def _create_allocation_row(payment, spec):
    amount = _money(spec.get('amount'))
    discount = _money(spec.get('discount_amount') or 0)
    if amount <= 0:
        raise ValueError('核销金额必须大于 0')
    if discount < 0:
        raise ValueError('折扣金额不能为负数')

    row = PaymentAllocate(payment=payment, amount=amount, discount_amount=discount)
    if payment.direction == Payment.Direction.RECEIVE:
        receivable = spec.get('receivable')
        if receivable is None:
            raise ValueError('收款核销必须指定应收单')
        target = Receivable.objects.select_for_update().get(pk=receivable.pk)
        if target.partner_id != payment.partner_id:
            raise ValueError('核销的应收单与收付款往来单位不一致')
        if amount + discount > target.open_amount:
            raise ValueError(f'应收 {target.code} 核销金额超出未收金额')
        _check_target_currency(payment, target)
        row.receivable = target
    else:
        payable = spec.get('payable')
        if payable is None:
            raise ValueError('付款核销必须指定应付单')
        target = Payable.objects.select_for_update().get(pk=payable.pk)
        if target.partner_id != payment.partner_id:
            raise ValueError('核销的应付单与收付款往来单位不一致')
        if amount + discount > target.open_amount:
            raise ValueError(f'应付 {target.code} 核销金额超出未付金额')
        _check_target_currency(payment, target)
        row.payable = target
    row.save()
    return amount


@transaction.atomic
def apply_payment_balances(payment):
    """核销余额落账（Payment complete 后）：应收/应付累加已收/已付。"""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    for row in payment.allocations.filter(applied=False).select_related('receivable', 'payable'):
        delta = row.amount + row.discount_amount
        if row.receivable_id:
            target = Receivable.objects.select_for_update().get(pk=row.receivable_id)
            target.received_amount += delta
            target.save(update_fields=['received_amount', 'updated_at'])
            target.refresh_status()
        else:
            target = Payable.objects.select_for_update().get(pk=row.payable_id)
            target.paid_amount += delta
            target.save(update_fields=['paid_amount', 'updated_at'])
            target.refresh_status()
        PaymentAllocate.objects.filter(pk=row.pk).update(applied=True)
    if payment.allocations.exists():
        Payment.objects.filter(pk=payment.pk).update(applied=True)
        payment.applied = True
    return payment


@transaction.atomic
def unapply_payment_balances(payment):
    """冲销收付款：回退应收/应付余额。"""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    for row in payment.allocations.filter(applied=True).select_related('receivable', 'payable'):
        delta = row.amount + row.discount_amount
        if row.receivable_id:
            target = Receivable.objects.select_for_update().get(pk=row.receivable_id)
            target.received_amount -= delta
            target.save(update_fields=['received_amount', 'updated_at'])
            target.refresh_status()
        else:
            target = Payable.objects.select_for_update().get(pk=row.payable_id)
            target.paid_amount -= delta
            target.save(update_fields=['paid_amount', 'updated_at'])
            target.refresh_status()
        PaymentAllocate.objects.filter(pk=row.pk).update(applied=False)
    Payment.objects.filter(pk=payment.pk).update(applied=False)
    payment.applied = False
    return payment


@transaction.atomic
def allocate_payment(payment, allocations, operator=None):
    """预收/预付后续核销：追加核销行并重过账（幂等重建分录）。"""
    from .posting import post_payment

    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.doc_status != DocStatus.COMPLETED:
        raise ValueError('仅已完成的收付款可以继续核销')
    for spec in allocations or ():
        _create_allocation_row(payment, spec)
    post_payment(payment)
    apply_payment_balances(payment)
    return payment


@transaction.atomic
def reverse_payment_document(payment, operator=None):
    """冲销收付款：回退余额并生成红字分录。"""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.doc_status != DocStatus.COMPLETED:
        raise ValueError('仅已完成的收付款可以冲销')
    return apply_action(payment, DocAction.REVERSE, operator=operator)


@transaction.atomic
def register_payment(payable, amount, *, operator=None, method='bank', paid_at=None, note=''):
    """应付付款登记（兼容旧入口）：统一落 Payment 并核销应付。"""
    if amount is None or amount <= 0:
        raise ValueError('付款金额必须为正数')
    payable = Payable.objects.select_for_update().get(pk=payable.pk)
    if amount > payable.open_amount:
        raise ValueError(f'付款金额超出未付金额（未付 {payable.open_amount}，本次 {amount}）')
    return create_payment(
        direction=Payment.Direction.PAY,
        partner=payable.partner,
        amount=amount,
        method=method or Payment.Method.BANK,
        doc_date=paid_at,
        operator=operator,
        note=note or '',
        allocations=[{'payable': payable, 'amount': amount}],
    )


@transaction.atomic
def create_allocation(*, partner, lines, doc_date=None, operator=None, schema=None,
                      currency=None, note=''):
    """手工核销：应收/应付对冲，借贷两侧合计须相等。"""
    doc_date = doc_date or timezone.localdate()
    schema = schema or default_schema()
    currency = currency or schema.currency
    allocation = Allocation.objects.create(
        doc_no=next_number('allocation'),
        doc_date=doc_date,
        schema=schema,
        currency=currency,
        partner=partner,
        note=note or '',
        org_id=user_org_id(operator),
        created_by=operator,
    )
    for spec in lines or ():
        amount = _money(spec.get('amount'))
        if amount <= 0:
            raise ValueError('核销金额必须大于 0')
        line = AllocationLine(allocation=allocation, amount=amount)
        if spec.get('payable') is not None:
            line.payable = Payable.objects.select_for_update().get(pk=spec['payable'].pk)
        elif spec.get('receivable') is not None:
            line.receivable = Receivable.objects.select_for_update().get(pk=spec['receivable'].pk)
        else:
            raise ValueError('核销行必须指定应收或应付')
        line.save()

    validate_allocation(allocation)
    return apply_action(allocation, DocAction.COMPLETE, operator=operator)


@transaction.atomic
def apply_allocation_balances(allocation):
    if allocation.applied:
        return allocation
    for line in allocation.lines.select_related('receivable', 'payable'):
        if line.receivable_id:
            target = Receivable.objects.select_for_update().get(pk=line.receivable_id)
            target.received_amount += line.amount
            target.save(update_fields=['received_amount', 'updated_at'])
            target.refresh_status()
        else:
            target = Payable.objects.select_for_update().get(pk=line.payable_id)
            target.paid_amount += line.amount
            target.save(update_fields=['paid_amount', 'updated_at'])
            target.refresh_status()
    Allocation.objects.filter(pk=allocation.pk).update(applied=True)
    allocation.applied = True
    return allocation


@transaction.atomic
def unapply_allocation_balances(allocation):
    if not allocation.applied:
        return allocation
    for line in allocation.lines.select_related('receivable', 'payable'):
        if line.receivable_id:
            target = Receivable.objects.select_for_update().get(pk=line.receivable_id)
            target.received_amount -= line.amount
            target.save(update_fields=['received_amount', 'updated_at'])
            target.refresh_status()
        else:
            target = Payable.objects.select_for_update().get(pk=line.payable_id)
            target.paid_amount -= line.amount
            target.save(update_fields=['paid_amount', 'updated_at'])
            target.refresh_status()
    Allocation.objects.filter(pk=allocation.pk).update(applied=False)
    allocation.applied = False
    return allocation


def payment_summary(payment):
    validate_payment(payment)
    return {
        'allocated': payment.allocated_amount,
        'unallocated': payment.unallocated_amount,
    }


class CashError(ValueError):
    pass


def validate_cash(cash, *, check_open=True):
    from accounting.services import AccountingError, period_is_open

    if check_open:
        try:
            period_is_open(cash.doc_date, cash.doc_type)
        except AccountingError as exc:
            raise CashError(str(exc)) from exc
    book = cash.cash_book
    if not book.is_active:
        raise CashError('现金账户已停用')
    lines = list(cash.lines.select_related('account'))
    if not lines:
        raise CashError('现金单据至少需要一行明细')
    for index, line in enumerate(lines, start=1):
        label = line.line_no or index
        if line.kind not in CashLine.Kind.values:
            raise CashError(f'第 {label} 行收付方向不正确')
        if line.amount is None or line.amount <= 0:
            raise CashError(f'第 {label} 行金额必须大于 0')
        if line.account.is_summary:
            raise CashError(f'第 {label} 行科目 {line.account.code} 是汇总科目，不能记账')
        if not line.account.is_active:
            raise CashError(f'第 {label} 行科目 {line.account.code} 未启用')
    return lines


@transaction.atomic
def create_cash(*, cash_book, lines, doc_date=None, operator=None, description='',
                auto_complete=True):
    """登记现金收付：默认同步过账到现金账户科目。"""
    doc_date = doc_date or timezone.localdate()
    schema = default_schema()
    currency = cash_book.currency or schema.currency
    cash = Cash.objects.create(
        doc_no=next_number('cash'),
        doc_date=doc_date,
        schema=schema,
        currency=currency,
        cash_book=cash_book,
        description=description or '',
        org_id=user_org_id(operator),
        created_by=operator,
    )
    for index, spec in enumerate(lines or (), start=1):
        amount = _money(spec.get('amount'))
        if amount <= 0:
            raise CashError('现金明细金额必须大于 0')
        if spec.get('kind') not in CashLine.Kind.values:
            raise CashError('现金明细方向不正确')
        CashLine.objects.create(
            cash=cash,
            line_no=index,
            kind=spec['kind'],
            account=spec['account'],
            amount=amount,
            description=spec.get('description', '') or '',
            partner=spec.get('partner'),
        )
    validate_cash(cash)
    if auto_complete:
        cash = apply_action(cash, DocAction.COMPLETE, operator=operator)
    return cash


def ensure_employee_partner(user):
    """员工作为应付往来单位（复用 EMPLOYEE 类型，按用户唯一）。

    项目工时费用与 HR 薪资共用同一员工往来单位，避免同一员工多条应付对象。
    """
    from partners.models import BusinessPartner

    marker = f'员工往来（{user.username}）'
    legacy_marker = f'项目工时费用往来（{user.username}）'
    partner = BusinessPartner.objects.filter(
        type=BusinessPartner.Type.EMPLOYEE, note__in=[marker, legacy_marker],
    ).first()
    if partner is not None:
        return partner
    name = user.get_full_name() or user.username
    return BusinessPartner.objects.create(
        type=BusinessPartner.Type.EMPLOYEE, name=name, credit_days=0, note=marker,
    )


# ---------------------------------------------------------------------------
# M3 遗留第 6 项：商城 B2C 已收款订单交付后生成应收并自动核销
# ---------------------------------------------------------------------------

MALL_PARTNER_NAME = '商城买家'
MALL_PARTNER_NOTE = '商城 C 端应收归集往来单位（D18：C 端买家不入主数据，按此归集挂应收）'
MALL_REFUNDED_STATUSES = ('approved', 'completed')


def mall_receivable_partner():
    """商城 C 端应收的归集往来单位（单条，按名称幂等）。

    D18 决定「商城 C 端买家不入往来单位主数据」，因此不为每个买家建档，而是沿用
    POS 散客的做法：所有 B2C 应收挂在这一条归集对象上，应收/账龄报表按订单号区分。
    """
    from partners.models import BusinessPartner

    partner = BusinessPartner.objects.filter(
        name=MALL_PARTNER_NAME, type__in=('customer', 'both'), is_active=True,
    ).order_by('id').first()
    if partner is not None:
        return partner
    return BusinessPartner.objects.create(
        name=MALL_PARTNER_NAME, type=BusinessPartner.Type.CUSTOMER,
        credit_days=0, is_active=True, note=MALL_PARTNER_NOTE,
    )


@transaction.atomic
def sync_mall_delivery_receivable(order):
    """商城订单交付/退款后的应收台账（幂等，可重复调用）。

    口径（务必看清，避免误以为重复计账）：
    - 收入与银行分录仍由 `orders.posting.post_mall_order` 在支付成功时一次性生成
      （收款制，D 口径未变），这里**不建发票、不建收付款单、不落任何凭证**；
    - 本函数只补业务侧债权台账：交付即按订单应付总额挂应收，已收金额直接取自
      `orders.Payment(status='success')` 合计并即时核销（paid 未清为零即「已收清」）；
    - 退款（approved/completed）按退款金额冲减应收，清零后删除该应收，
      与 B2B 销售退货「原应收清零后删除」同口径。
    - 拆单场景只在承载收款的主单上挂一条应收，子单跳过。
    """
    from django.db.models import Sum

    if order is None or order.parent_order_id:
        return None

    paid = order.payments.filter(status='success').aggregate(
        total=Sum('amount'),
    )['total'] or Decimal('0')
    if paid <= 0:
        return None            # 未收款（如货到付款尚未收款）不生成应收

    refunded = order.refunds.filter(
        status__in=MALL_REFUNDED_STATUSES,
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
    if order.status == 'refunded':
        # 整单退款走 `refund_order`（只转状态 + 红冲凭证，不建 Refund 行）：应收全额冲销
        amount = Decimal('0')
    else:
        amount = _money(order.final_amount - refunded)
    received = _money(max(paid - refunded, Decimal('0')))

    receivable = Receivable.objects.select_for_update().filter(mall_order=order).first()
    if amount <= 0:
        if receivable is not None:
            receivable.delete()
        return None

    schema = default_schema()
    if receivable is None:
        receivable = Receivable(
            code=next_number('receivable'),
            partner=mall_receivable_partner(),
            mall_order=order,
            amount=amount,
            currency=schema.currency,
            note=f'商城订单 {order.order_number} 交付应收（已收金额自动核销）',
            org=order.org,
            created_by=getattr(order, 'user', None),
        )
    else:
        receivable.amount = amount
    receivable.received_amount = _money(min(received, amount))
    receivable.save()
    receivable.refresh_status()
    return receivable
