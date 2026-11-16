"""M3-6 销售员佣金：规则 → 周期计算 → 佣金单 → 应付。

与平台抽佣 `settlement`（按类目对入驻商抽佣）是两套独立机制：
- 本模块按销售员/品类规则，对**回款额**或**开票额**计提，生成员工应付；
- 不读取、不写入 `settlement` 的佣金规则与结算单。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounting.models import Invoice
from common_doc.doc_status import DocStatus
from core.services import next_number
from finance.models import Payable, Payment, PaymentAllocate
from partners.models import BusinessPartner
from roles.data_scope import scope_kwargs

from .models import CommissionLine, CommissionRule, CommissionRun

MONEY = Decimal('0.01')
RATE = Decimal('0.0001')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _rate(value):
    return Decimal(value or 0).quantize(RATE, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 规则
# ---------------------------------------------------------------------------

def _validate_rule(name, rate, basis, effective_from, effective_to):
    if not (name or '').strip():
        raise ValueError('规则名称不能为空')
    if basis not in CommissionRule.Basis.values:
        raise ValueError('计提基数不正确')
    rate = _rate(rate)
    if rate < 0 or rate > 100:
        raise ValueError('佣金比例必须在 0–100 之间')
    if effective_from and effective_to and effective_from > effective_to:
        raise ValueError('生效日期不能晚于失效日期')
    return rate


@transaction.atomic
def create_rule(*, name, salesperson=None, category=None, basis=CommissionRule.Basis.COLLECTION,
                rate=0, priority=0, effective_from=None, effective_to=None,
                is_active=True, note='', operator=None):
    rate = _validate_rule(name, rate, basis, effective_from, effective_to)
    return CommissionRule.objects.create(
        name=name.strip(), salesperson=salesperson, category=category, basis=basis,
        rate=rate, priority=priority or 0, effective_from=effective_from,
        effective_to=effective_to, is_active=is_active, note=note, created_by=operator,
    )


@transaction.atomic
def update_rule(rule, **fields):
    rule = CommissionRule.objects.select_for_update().get(pk=rule.pk)
    salesperson = fields.pop('salesperson', rule.salesperson)
    category = fields.pop('category', rule.category)
    name = fields.pop('name', rule.name)
    rate = fields.pop('rate', rule.rate)
    basis = fields.pop('basis', rule.basis)
    effective_from = fields.pop('effective_from', rule.effective_from)
    effective_to = fields.pop('effective_to', rule.effective_to)
    _validate_rule(name, rate, basis, effective_from, effective_to)

    rule.name = name.strip()
    rule.salesperson = salesperson
    rule.category = category
    rule.rate = _rate(rate)
    rule.basis = basis
    rule.effective_from = effective_from
    rule.effective_to = effective_to
    for field in ('priority', 'is_active', 'note'):
        if field in fields:
            setattr(rule, field, fields[field])
    rule.save()
    return rule


def delete_rule(rule):
    rule.delete()


def resolve_rule(salesperson, category, on_date, basis):
    """取最具体的有效规则：销售员+品类 > 销售员 > 品类 > 默认，同级按优先级。"""
    rules = (
        CommissionRule.objects.filter(is_active=True, basis=basis)
        .filter(Q(effective_from__isnull=True) | Q(effective_from__lte=on_date))
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=on_date))
        .filter(Q(salesperson__isnull=True) | Q(salesperson=salesperson))
    )
    if category is None:
        rules = rules.filter(category__isnull=True)
    else:
        rules = rules.filter(Q(category__isnull=True) | Q(category=category))

    best = None
    best_key = None
    for rule in rules:
        specificity = 0
        if salesperson is not None and rule.salesperson_id == salesperson.pk:
            specificity += 2
        if category is not None and rule.category_id == category.pk:
            specificity += 2
        key = (specificity, rule.priority, rule.pk)
        if best_key is None or key > best_key:
            best, best_key = rule, key
    return best


def _rule_for_product(product, salesperson, on_date, basis):
    """按商品品类匹配规则；无品类规则时回退到默认（品类为空）规则。"""
    if product is not None:
        for category in product.categories.all().order_by('id'):
            rule = resolve_rule(salesperson, category, on_date, basis)
            if rule is not None:
                return rule, category
    return resolve_rule(salesperson, None, on_date, basis), None


# ---------------------------------------------------------------------------
# 佣金单
# ---------------------------------------------------------------------------

@transaction.atomic
def create_run(*, salesperson, period_start, period_end, basis=CommissionRule.Basis.COLLECTION,
               operator=None, note=''):
    if salesperson is None:
        raise ValueError('必须指定销售员')
    if period_start is None or period_end is None:
        raise ValueError('必须指定佣金周期')
    if period_end < period_start:
        raise ValueError('周期结束日期不能早于开始日期')
    if basis not in CommissionRule.Basis.values:
        raise ValueError('计提基数不正确')
    overlap = CommissionRun.objects.filter(
        salesperson=salesperson, basis=basis,
        status__in=[
            CommissionRun.Status.DRAFT, CommissionRun.Status.CALCULATED,
            CommissionRun.Status.POSTED,
        ],
        period_start__lte=period_end, period_end__gte=period_start,
    ).exists()
    if overlap:
        raise ValueError('该销售员在此周期已有佣金单（同计提基数）')
    return CommissionRun.objects.create(
        code=next_number('commission_run'),
        salesperson=salesperson,
        basis=basis,
        period_start=period_start,
        period_end=period_end,
        note=note,
        created_by=operator,
        **scope_kwargs(CommissionRun, operator),
    )


def _invoice_salesperson(invoice):
    order = invoice.sales_order
    return order.salesperson if order is not None else None


def _make_row(*, source_key, base_amount, rule, category, invoice=None,
              invoice_line=None, payment_allocation=None, note=''):
    base_amount = _money(base_amount)
    if base_amount <= 0 or rule is None or rule.rate <= 0:
        return None
    amount = _money(base_amount * rule.rate / Decimal('100'))
    if amount <= 0:
        return None
    return {
        'source_key': source_key,
        'invoice': invoice,
        'invoice_line': invoice_line,
        'payment_allocation': payment_allocation,
        'category': category,
        'rule': rule,
        'base_amount': base_amount,
        'rate': rule.rate,
        'amount': amount,
        'note': note,
    }


def _collection_rows(run):
    """回款额口径：周期内核销的收款，按发票行价税合计比例分摊后逐行计提。"""
    allocations = (
        PaymentAllocate.objects.filter(
            receivable__isnull=False,
            payment__direction=Payment.Direction.RECEIVE,
            payment__doc_status=DocStatus.COMPLETED,
            payment__doc_date__gte=run.period_start,
            payment__doc_date__lte=run.period_end,
        )
        .select_related('payment', 'receivable__sales_invoice__sales_order')
        .order_by('payment__doc_date', 'id')
    )
    rows = []
    for allocation in allocations:
        invoice = allocation.receivable.sales_invoice
        if invoice is None or invoice.direction != Invoice.Direction.SALES or invoice.is_return:
            continue
        if invoice.doc_status != DocStatus.COMPLETED:
            continue
        salesperson = _invoice_salesperson(invoice)
        if salesperson is None or salesperson.pk != run.salesperson_id:
            continue

        invoice_lines = list(
            invoice.lines.select_related('product')
            .prefetch_related('product__categories')
            .order_by('line_no', 'id')
        )
        line_totals = [(line, _money(line.net_amount + line.tax_amount)) for line in invoice_lines]
        invoice_total = _money(sum(total for _, total in line_totals))
        if invoice_total <= 0:
            continue

        collected = _money(allocation.amount)
        remaining = collected
        for index, (line, line_total) in enumerate(line_totals):
            if index == len(line_totals) - 1:
                share = remaining
            else:
                share = _money(collected * line_total / invoice_total)
                remaining = _money(remaining - share)
            if share <= 0:
                continue
            rule, category = _rule_for_product(
                line.product, run.salesperson, allocation.payment.doc_date, run.basis,
            )
            row = _make_row(
                source_key=f'alloc:{allocation.pk}:line:{line.pk}',
                base_amount=share,
                rule=rule,
                category=category,
                invoice=invoice,
                invoice_line=line,
                payment_allocation=allocation,
                note=f'回款 {allocation.payment.doc_no} 分摊',
            )
            if row is not None:
                rows.append(row)
    return rows


def _invoice_rows(run):
    """开票额口径：周期内已过账销售发票，按行不含税金额计提。"""
    invoices = (
        Invoice.objects.filter(
            direction=Invoice.Direction.SALES,
            doc_status=DocStatus.COMPLETED,
            is_return=False,
            doc_date__gte=run.period_start,
            doc_date__lte=run.period_end,
        )
        .select_related('sales_order')
        .prefetch_related('lines__product__categories')
        .order_by('doc_date', 'id')
    )
    rows = []
    for invoice in invoices:
        salesperson = _invoice_salesperson(invoice)
        if salesperson is None or salesperson.pk != run.salesperson_id:
            continue
        for line in invoice.lines.all():
            rule, category = _rule_for_product(
                line.product, run.salesperson, invoice.doc_date, run.basis,
            )
            row = _make_row(
                source_key=f'invoice:{invoice.pk}:line:{line.pk}',
                base_amount=line.net_amount,
                rule=rule,
                category=category,
                invoice=invoice,
                invoice_line=line,
            )
            if row is not None:
                rows.append(row)
    return rows


@transaction.atomic
def calculate_run(run, operator=None):
    run = CommissionRun.objects.select_for_update().get(pk=run.pk)
    if run.status not in (CommissionRun.Status.DRAFT, CommissionRun.Status.CALCULATED):
        raise ValueError('佣金单已生成应付或已取消，不能重新计算')

    run.lines.all().delete()
    rows = _collection_rows(run) if run.basis == CommissionRule.Basis.COLLECTION else _invoice_rows(run)
    CommissionLine.objects.bulk_create([
        CommissionLine(run=run, **row) for row in rows
    ])

    run.total_base = _money(sum(row['base_amount'] for row in rows))
    run.total_amount = _money(sum(row['amount'] for row in rows))
    run.line_count = len(rows)
    run.status = CommissionRun.Status.CALCULATED
    run.calculated_at = timezone.now()
    run.save(update_fields=[
        'total_base', 'total_amount', 'line_count', 'status', 'calculated_at', 'updated_at',
    ])
    return run


def ensure_salesperson_partner(salesperson):
    """销售员作为佣金往来单位（Compiere 口径：销售员也是 BPartner）。"""
    marker = f'销售员佣金往来（{salesperson.username}）'
    partner = BusinessPartner.objects.filter(
        type=BusinessPartner.Type.EMPLOYEE, note=marker,
    ).first()
    if partner is not None:
        return partner
    name = salesperson.get_full_name() or salesperson.username
    return BusinessPartner.objects.create(
        type=BusinessPartner.Type.EMPLOYEE,
        name=name,
        credit_days=0,
        note=marker,
    )


@transaction.atomic
def post_run(run, operator=None):
    run = CommissionRun.objects.select_for_update().get(pk=run.pk)
    if run.payable_id is not None or run.status == CommissionRun.Status.POSTED:
        raise ValueError('佣金单已生成应付')
    if run.status != CommissionRun.Status.CALCULATED:
        raise ValueError('仅已计算的佣金单可生成应付')
    if run.total_amount <= 0:
        raise ValueError('佣金金额为 0，不能生成应付')

    partner = ensure_salesperson_partner(run.salesperson)
    payable = Payable.objects.create(
        code=next_number('payable'),
        partner=partner,
        amount=run.total_amount,
        due_date=run.period_end,
        note=f'销售员佣金 {run.code}（{run.salesperson.username}）',
    )
    run.payable = payable
    run.status = CommissionRun.Status.POSTED
    run.posted_at = timezone.now()
    run.save(update_fields=['payable', 'status', 'posted_at', 'updated_at'])
    return run


@transaction.atomic
def cancel_run(run, operator=None):
    run = CommissionRun.objects.select_for_update().get(pk=run.pk)
    if run.status == CommissionRun.Status.POSTED:
        raise ValueError('已生成应付的佣金单不能取消')
    if run.status == CommissionRun.Status.CANCELLED:
        raise ValueError('佣金单已取消')
    run.status = CommissionRun.Status.CANCELLED
    run.cancelled_at = timezone.now()
    run.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    return run


@transaction.atomic
def delete_run(run):
    run = CommissionRun.objects.select_for_update().get(pk=run.pk)
    if run.status != CommissionRun.Status.DRAFT:
        raise ValueError('仅草稿佣金单可删除')
    run.delete()
