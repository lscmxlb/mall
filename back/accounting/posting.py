"""过账适配器（spec §5.3 §5.4）：Fact 是可重算的派生层，先删旧分录再重建。"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from common_doc.doc_status import DocStatus, Posted

from .budget import check_budget
from .engine import Entry, post_document_fact, reverse_document_fact
from .models import (
    Fact,
    FactLine,
    Invoice,
    Journal,
    SchemaDefaultAccount,
    validate_invoice,
    validate_journal,
)
from .services import AccountingError, period_is_open, resolve_account

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def _conversion_rate(journal):
    rate = journal.conversion_rate or Decimal('1')
    if journal.currency_id == journal.schema.currency_id:
        return Decimal('1')
    if rate <= 0:
        raise AccountingError('外币凭证必须填写大于 0 的折算汇率')
    return rate


def _base_amounts(lines, rate):
    """按汇率折算本位币；尾差落在金额最大的同侧行，保证本位币也借贷平衡。"""
    rows = [[_money(line.debit * rate), _money(line.credit * rate)] for line in lines]
    diff = sum(row[0] for row in rows) - sum(row[1] for row in rows)
    if diff:
        side = 0 if diff > 0 else 1
        candidates = [index for index, row in enumerate(rows) if row[side] > 0]
        if not candidates:
            raise AccountingError('外币折算后借贷不平衡')
        index = max(candidates, key=lambda i: rows[i][side])
        rows[index][side] = _money(rows[index][side] - abs(diff))
        if rows[index][side] < 0:
            raise AccountingError('外币折算尾差无法补平')
    if sum(row[0] for row in rows) != sum(row[1] for row in rows):
        raise AccountingError('外币折算后借贷不平衡')
    return rows


def _delete_original_fact(journal):
    Fact.objects.filter(
        doc_type=journal.doc_type,
        doc_id=journal.pk,
        schema=journal.schema,
        posting_type=Fact.PostingType.ACTUAL,
        kind=Fact.Kind.ORIGINAL,
    ).delete()


@transaction.atomic
def post_journal(journal):
    """生成实际过账分录；重复调用幂等（先删旧 Fact 再重建）。"""
    journal = Journal.objects.select_for_update().get(pk=journal.pk)
    validate_journal(journal)
    period = period_is_open(journal.doc_date, journal.doc_type)
    rate = _conversion_rate(journal)
    lines = list(journal.lines.select_related('account').order_by('line_no', 'id'))
    base_amounts = _base_amounts(lines, rate)

    _delete_original_fact(journal)
    check_budget(
        schema=journal.schema,
        date_acct=journal.doc_date,
        rows=[
            (line.account, line.org or journal.org, base_amounts[index][0], base_amounts[index][1])
            for index, line in enumerate(lines)
        ],
        doc_type=journal.doc_type,
        doc_id=journal.pk,
        doc_no=journal.doc_no,
        description=journal.description or '',
    )
    fact = Fact.objects.create(
        doc_type=journal.doc_type,
        doc_id=journal.pk,
        doc_no=journal.doc_no,
        schema=journal.schema,
        posting_type=Fact.PostingType.ACTUAL,
        kind=Fact.Kind.ORIGINAL,
        date_acct=journal.doc_date,
        period=period,
        currency=journal.currency,
        conversion_rate=rate,
        description=journal.description,
        org=journal.org,
        created_by=journal.created_by,
    )
    FactLine.objects.bulk_create([
        FactLine(
            fact=fact,
            line_no=line.line_no or index + 1,
            account=line.account,
            description=line.description,
            amount_source_dr=line.debit,
            amount_source_cr=line.credit,
            amount_acct_dr=base_amounts[index][0],
            amount_acct_cr=base_amounts[index][1],
            partner=line.partner,
            product=line.product,
            org=line.org or journal.org,
            source_line_id=line.pk,
        )
        for index, line in enumerate(lines)
    ])

    journal.posted = Posted.POSTED
    journal.posting_note = ''
    journal.period = period
    journal.save(update_fields=['posted', 'posting_note', 'period'])
    return fact


@transaction.atomic
def repost_journal(journal):
    """重过账：只允许未作废/未冲销的凭证，Fact 先删后建。"""
    journal = Journal.objects.select_for_update().get(pk=journal.pk)
    if journal.doc_status in (DocStatus.REVERSED, DocStatus.VOIDED):
        raise AccountingError('已冲销或作废的凭证不能重过账')
    return post_journal(journal)


@transaction.atomic
def reverse_journal(journal):
    """冲销：生成借贷对调的 reversal Fact，记账日期取当前日期。"""
    journal = Journal.objects.select_for_update().get(pk=journal.pk)
    original = Fact.objects.filter(
        doc_type=journal.doc_type, doc_id=journal.pk, kind=Fact.Kind.ORIGINAL,
    ).first()
    if original is None:
        raise AccountingError('凭证没有原始过账分录，不能冲销')
    if Fact.objects.filter(
        doc_type=journal.doc_type, doc_id=journal.pk, kind=Fact.Kind.REVERSAL,
    ).exists():
        raise AccountingError('凭证已冲销')

    today = timezone.localdate()
    period = period_is_open(today, journal.doc_type)
    description = f'冲销 {journal.doc_no}'
    if journal.description.startswith('[结转]'):
        description = f'[结转冲销] {journal.doc_no}'
    elif journal.description.startswith('[年结]'):
        description = f'[年结冲销] {journal.doc_no}'
    reversal = Fact.objects.create(
        doc_type=journal.doc_type,
        doc_id=journal.pk,
        doc_no=journal.doc_no,
        schema=original.schema,
        posting_type=original.posting_type,
        kind=Fact.Kind.REVERSAL,
        reversal_of=original,
        date_acct=today,
        period=period,
        currency=original.currency,
        conversion_rate=original.conversion_rate,
        description=description,
        org=journal.org,
        created_by=journal.created_by,
    )
    FactLine.objects.bulk_create([
        FactLine(
            fact=reversal,
            line_no=line.line_no,
            account=line.account,
            description=line.description,
            amount_source_dr=line.amount_source_cr,
            amount_source_cr=line.amount_source_dr,
            amount_acct_dr=line.amount_acct_cr,
            amount_acct_cr=line.amount_acct_dr,
            partner=line.partner,
            product=line.product,
            org=line.org,
            source_line_id=line.source_line_id,
        )
        for line in original.lines.all()
    ])
    return reversal


def _invoice_entries(invoice):
    """采购：借 库存+进项税 / 贷 应付；销售：借 应收 / 贷 收入+销项税。

    M3-3：挂三单匹配的采购发票改为「借 GRIR（按采购单价冲暂估）+ 进项税
    ± 采购价差 / 贷 应付」，避免与库存收货重复入账；红字发票反向记
    「借 应付 / 贷 GRIR + 进项税」，价差同样落采购价差科目。
    """
    schema = invoice.schema
    lines = list(invoice.lines.select_related('product', 'purchase_order_item').order_by('line_no', 'id'))
    entries = []
    if invoice.direction == Invoice.Direction.PURCHASE:
        if invoice.is_return:
            return _purchase_return_entries(invoice, lines, schema)
        if invoice.purchase_order_id or any(line.purchase_order_item_id for line in lines):
            return _matched_purchase_entries(invoice, lines, schema)
        inventory = resolve_account(schema, SchemaDefaultAccount.Key.INVENTORY)
        tax_input = resolve_account(schema, SchemaDefaultAccount.Key.TAX_INPUT)
        payable = resolve_account(schema, SchemaDefaultAccount.Key.PAYABLE)
        net_total = tax_total = Decimal('0')
        for line in lines:
            description = line.description or invoice.description
            if line.net_amount > 0:
                entries.append(Entry(
                    account=inventory, debit=line.net_amount, description=description,
                    product=line.product, quantity=line.quantity, source_line_id=line.pk,
                ))
            if line.tax_amount > 0:
                entries.append(Entry(
                    account=tax_input, debit=line.tax_amount, description=description,
                    product=line.product, source_line_id=line.pk,
                ))
            net_total += line.net_amount
            tax_total += line.tax_amount
        entries.append(Entry(
            account=payable, credit=net_total + tax_total, description=invoice.description,
            partner=invoice.partner, source_line_id=None,
        ))
    else:
        if invoice.is_return:
            return _sales_return_entries(invoice, lines, schema)
        receivable = resolve_account(schema, SchemaDefaultAccount.Key.RECEIVABLE)
        revenue = resolve_account(schema, SchemaDefaultAccount.Key.REVENUE)
        tax_output = resolve_account(schema, SchemaDefaultAccount.Key.TAX_OUTPUT)
        net_total = tax_total = Decimal('0')
        for line in lines:
            description = line.description or invoice.description
            if line.net_amount > 0:
                entries.append(Entry(
                    account=revenue, credit=line.net_amount, description=description,
                    product=line.product, quantity=line.quantity, source_line_id=line.pk,
                ))
            if line.tax_amount > 0:
                entries.append(Entry(
                    account=tax_output, credit=line.tax_amount, description=description,
                    product=line.product, source_line_id=line.pk,
                ))
            net_total += line.net_amount
            tax_total += line.tax_amount
        entries.append(Entry(
            account=receivable, debit=net_total + tax_total, description=invoice.description,
            partner=invoice.partner, source_line_id=None,
        ))
    return entries


def _variance_account(schema):
    return resolve_account(schema, SchemaDefaultAccount.Key.PRICE_VARIANCE)


def _sales_return_entries(invoice, lines, schema):
    """红字销售发票：借 收入 + 销项税 / 贷 应收（销售发票的完整反向）。"""
    entries = []
    receivable = resolve_account(schema, SchemaDefaultAccount.Key.RECEIVABLE)
    revenue = resolve_account(schema, SchemaDefaultAccount.Key.REVENUE)
    tax_output = resolve_account(schema, SchemaDefaultAccount.Key.TAX_OUTPUT)
    net_total = tax_total = Decimal('0')
    for line in lines:
        description = line.description or invoice.description
        if line.net_amount > 0:
            entries.append(Entry(
                account=revenue, debit=line.net_amount, description=description,
                product=line.product, quantity=line.quantity, source_line_id=line.pk,
            ))
        if line.tax_amount > 0:
            entries.append(Entry(
                account=tax_output, debit=line.tax_amount, description=description,
                product=line.product, source_line_id=line.pk,
            ))
        net_total += line.net_amount
        tax_total += line.tax_amount
    entries.append(Entry(
        account=receivable, credit=net_total + tax_total, description=invoice.description,
        partner=invoice.partner, source_line_id=None,
    ))
    return entries


def _matched_purchase_entries(invoice, lines, schema):
    """三单匹配采购发票：冲 GRIR，价差走采购价差，贷应付。"""
    entries = []
    grir = resolve_account(schema, SchemaDefaultAccount.Key.GRIR)
    tax_input = resolve_account(schema, SchemaDefaultAccount.Key.TAX_INPUT)
    payable = resolve_account(schema, SchemaDefaultAccount.Key.PAYABLE)
    variance = _variance_account(schema)
    net_total = tax_total = Decimal('0')
    for line in lines:
        description = line.description or invoice.description
        po_price = (
            Decimal(line.purchase_order_item.unit_price)
            if line.purchase_order_item_id else Decimal(line.unit_price)
        )
        clearing = _money(po_price * Decimal(line.quantity))
        diff = _money(line.net_amount - clearing)
        if clearing > 0:
            entries.append(Entry(
                account=grir, debit=clearing, description=description,
                product=line.product, quantity=line.quantity, source_line_id=line.pk,
            ))
        if diff > 0:
            entries.append(Entry(
                account=variance, debit=diff, description=f'采购价差 {description}',
                product=line.product, source_line_id=line.pk,
            ))
        elif diff < 0:
            entries.append(Entry(
                account=variance, credit=-diff, description=f'采购价差 {description}',
                product=line.product, source_line_id=line.pk,
            ))
        if line.tax_amount > 0:
            entries.append(Entry(
                account=tax_input, debit=line.tax_amount, description=description,
                product=line.product, source_line_id=line.pk,
            ))
        net_total += line.net_amount
        tax_total += line.tax_amount
    entries.append(Entry(
        account=payable, credit=net_total + tax_total, description=invoice.description,
        partner=invoice.partner, source_line_id=None,
    ))
    return entries


def _purchase_return_entries(invoice, lines, schema):
    """红字采购发票：借 应付 / 贷 GRIR（按采购单价）+ 进项税；价差落采购价差。"""
    entries = []
    grir = resolve_account(schema, SchemaDefaultAccount.Key.GRIR)
    tax_input = resolve_account(schema, SchemaDefaultAccount.Key.TAX_INPUT)
    payable = resolve_account(schema, SchemaDefaultAccount.Key.PAYABLE)
    variance = _variance_account(schema)
    net_total = tax_total = Decimal('0')
    for line in lines:
        description = line.description or invoice.description
        po_price = (
            Decimal(line.purchase_order_item.unit_price)
            if line.purchase_order_item_id else Decimal(line.unit_price)
        )
        clearing = _money(po_price * Decimal(line.quantity))
        diff = _money(line.net_amount - clearing)
        if clearing > 0:
            entries.append(Entry(
                account=grir, credit=clearing, description=description,
                product=line.product, quantity=line.quantity, source_line_id=line.pk,
            ))
        if diff > 0:
            entries.append(Entry(
                account=variance, credit=diff, description=f'采购价差 {description}',
                product=line.product, source_line_id=line.pk,
            ))
        elif diff < 0:
            entries.append(Entry(
                account=variance, debit=-diff, description=f'采购价差 {description}',
                product=line.product, source_line_id=line.pk,
            ))
        if line.tax_amount > 0:
            entries.append(Entry(
                account=tax_input, credit=line.tax_amount, description=description,
                product=line.product, source_line_id=line.pk,
            ))
        net_total += line.net_amount
        tax_total += line.tax_amount
    entries.append(Entry(
        account=payable, debit=net_total + tax_total, description=invoice.description,
        partner=invoice.partner, source_line_id=None,
    ))
    return entries


@transaction.atomic
def post_invoice(invoice):
    """生成进销发票实际分录；重复调用幂等（引擎先删旧 Fact 再重建）。"""
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    validate_invoice(invoice)
    fact = post_document_fact(invoice, _invoice_entries(invoice))
    from finance.tax_services import sync_invoice_taxes

    sync_invoice_taxes(invoice)
    if invoice.direction == Invoice.Direction.SALES:
        from finance.services import ensure_receivable

        ensure_receivable(invoice)
    elif invoice.purchase_order_id:
        from procurement.services import sync_payable_from_invoices

        sync_payable_from_invoices(invoice.purchase_order_id)
    return fact


@transaction.atomic
def repost_invoice(invoice):
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.doc_status in (DocStatus.REVERSED, DocStatus.VOIDED):
        raise AccountingError('已冲销或作废的发票不能重过账')
    return post_invoice(invoice)


@transaction.atomic
def reverse_invoice(invoice):
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    from finance.tax_services import remove_invoice_taxes

    remove_invoice_taxes(invoice)
    if invoice.direction == Invoice.Direction.SALES:
        from finance.services import remove_receivable

        remove_receivable(invoice)
    elif invoice.purchase_order_id:
        from procurement.services import sync_payable_from_invoices

        sync_payable_from_invoices(invoice.purchase_order_id)
    return reverse_document_fact(
        invoice,
        description=f'冲销 {invoice.doc_no}',
        missing_note='发票没有原始过账分录，不能冲销',
        reversed_note='发票已冲销',
    )


class JournalPostingAdapter:
    """common_doc 过账注册表适配器：journal complete 时由引擎调用。"""

    def post(self, doc):
        fact = post_journal(doc)
        doc.posted = Posted.POSTED
        doc.posting_note = ''
        doc.period_id = fact.period_id


class InvoicePostingAdapter:
    """common_doc 过账注册表适配器：invoice complete 时由引擎调用。"""

    def post(self, doc):
        fact = post_invoice(doc)
        doc.posted = Posted.POSTED
        doc.posting_note = ''
        doc.period_id = fact.period_id
