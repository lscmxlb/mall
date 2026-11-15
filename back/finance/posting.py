"""收付款 / 核销 / 现金过账适配器（spec §5.5 §5.6）：统一 Payment、Allocation 与 Cash。"""
from decimal import Decimal

from django.db import transaction

from accounting.engine import Entry, post_document_fact, reverse_document_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import AccountingError, resolve_account
from common_doc.doc_status import Posted

from .models import (
    Allocation,
    Cash,
    CashLine,
    Payment,
    validate_allocation,
    validate_payment,
)
from .services import validate_cash


def _settlement_account(payment):
    if payment.method == Payment.Method.BANK and payment.bank_account_id:
        account = payment.bank_account.gl_account
        if account.is_summary:
            raise AccountingError(f'银行账户科目 {account.code} 是汇总科目，不能记账')
        if not account.is_active:
            raise AccountingError(f'银行账户科目 {account.code} 未启用')
        return account
    key = (
        SchemaDefaultAccount.Key.CASH
        if payment.method == Payment.Method.CASH
        else SchemaDefaultAccount.Key.BANK
    )
    return resolve_account(payment.schema, key)


def _payment_entries(payment):
    """收款：借 银行/现金+折扣 / 贷 应收+预收；付款：借 应付+预付 / 贷 银行/现金+折扣。"""
    rows = list(payment.allocations.select_related('receivable', 'payable'))
    applied = sum((row.amount for row in rows), Decimal('0'))
    discount = sum((row.discount_amount for row in rows), Decimal('0'))
    unallocated = Decimal(payment.amount) - applied

    settlement = _settlement_account(payment)
    description = payment.note or f'{payment.get_direction_display()} {payment.doc_no}'
    entries = []
    if payment.direction == Payment.Direction.RECEIVE:
        receivable_account = resolve_account(payment.schema, SchemaDefaultAccount.Key.RECEIVABLE)
        entries.append(Entry(
            account=settlement, debit=payment.amount, description=description,
            partner=payment.partner,
        ))
        if applied + discount > 0:
            entries.append(Entry(
                account=receivable_account, credit=applied + discount, description=description,
                partner=payment.partner,
            ))
        if unallocated > 0:
            advance = resolve_account(
                payment.schema, SchemaDefaultAccount.Key.ADVANCE_RECEIVED,
            )
            entries.append(Entry(
                account=advance, credit=unallocated, description=description,
                partner=payment.partner,
            ))
        if discount > 0:
            discount_account = resolve_account(payment.schema, SchemaDefaultAccount.Key.DISCOUNT)
            entries.append(Entry(
                account=discount_account, debit=discount, description='现金折扣',
                partner=payment.partner,
            ))
    else:
        payable_account = resolve_account(payment.schema, SchemaDefaultAccount.Key.PAYABLE)
        entries.append(Entry(
            account=settlement, credit=payment.amount, description=description,
            partner=payment.partner,
        ))
        if applied + discount > 0:
            entries.append(Entry(
                account=payable_account, debit=applied + discount, description=description,
                partner=payment.partner,
            ))
        if unallocated > 0:
            prepaid = resolve_account(payment.schema, SchemaDefaultAccount.Key.PREPAID)
            entries.append(Entry(
                account=prepaid, debit=unallocated, description=description,
                partner=payment.partner,
            ))
        if discount > 0:
            discount_account = resolve_account(payment.schema, SchemaDefaultAccount.Key.DISCOUNT)
            entries.append(Entry(
                account=discount_account, credit=discount, description='现金折扣',
                partner=payment.partner,
            ))
    return entries


@transaction.atomic
def post_payment(payment):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    validate_payment(payment, check_open=False)
    return post_document_fact(payment, _payment_entries(payment))


@transaction.atomic
def reverse_payment(payment):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    return reverse_document_fact(
        payment,
        description=f'冲销收付款 {payment.doc_no}',
        missing_note='收付款没有原始过账分录，不能冲销',
        reversed_note='收付款已冲销',
    )


def _allocation_entries(allocation):
    rows = list(allocation.lines.select_related('receivable', 'payable'))
    payable_account = resolve_account(allocation.schema, SchemaDefaultAccount.Key.PAYABLE)
    receivable_account = resolve_account(allocation.schema, SchemaDefaultAccount.Key.RECEIVABLE)
    description = allocation.note or f'核销 {allocation.doc_no}'
    entries = []
    for line in rows:
        if line.payable_id:
            entries.append(Entry(
                account=payable_account, debit=line.amount,
                description=description, partner=allocation.partner,
            ))
        else:
            entries.append(Entry(
                account=receivable_account, credit=line.amount,
                description=description, partner=allocation.partner,
            ))
    return entries


@transaction.atomic
def post_allocation(allocation):
    allocation = Allocation.objects.select_for_update().get(pk=allocation.pk)
    validate_allocation(allocation, check_open=False)
    return post_document_fact(allocation, _allocation_entries(allocation))


@transaction.atomic
def reverse_allocation(allocation):
    allocation = Allocation.objects.select_for_update().get(pk=allocation.pk)
    return reverse_document_fact(
        allocation,
        description=f'冲销核销单 {allocation.doc_no}',
        missing_note='核销单没有原始过账分录，不能冲销',
        reversed_note='核销单已冲销',
    )


class PaymentPostingAdapter:
    """common_doc 注册表适配器：payment complete 时由引擎调用。"""

    def post(self, doc):
        fact = post_payment(doc)
        doc.posted = Posted.POSTED
        doc.posting_note = ''
        doc.period_id = fact.period_id


class AllocationPostingAdapter:
    """common_doc 注册表适配器：allocation complete 时由引擎调用。"""

    def post(self, doc):
        fact = post_allocation(doc)
        doc.posted = Posted.POSTED
        doc.posting_note = ''
        doc.period_id = fact.period_id


def _cash_entries(cash):
    cash_account = cash.cash_book.gl_account
    if cash_account.is_summary:
        raise AccountingError(f'现金账户科目 {cash_account.code} 是汇总科目，不能记账')
    if not cash_account.is_active:
        raise AccountingError(f'现金账户科目 {cash_account.code} 未启用')
    description = cash.description or f'现金收支 {cash.doc_no}'
    entries = []
    for line in cash.lines.select_related('account').order_by('line_no', 'id'):
        line_description = line.description or description
        if line.kind == CashLine.Kind.IN:
            entries.append(Entry(
                account=cash_account, debit=line.amount, description=line_description,
                partner=line.partner, source_line_id=line.pk,
            ))
            entries.append(Entry(
                account=line.account, credit=line.amount, description=line_description,
                partner=line.partner, source_line_id=line.pk,
            ))
        else:
            entries.append(Entry(
                account=line.account, debit=line.amount, description=line_description,
                partner=line.partner, source_line_id=line.pk,
            ))
            entries.append(Entry(
                account=cash_account, credit=line.amount, description=line_description,
                partner=line.partner, source_line_id=line.pk,
            ))
    return entries


@transaction.atomic
def post_cash(cash):
    cash = Cash.objects.select_for_update().get(pk=cash.pk)
    validate_cash(cash, check_open=False)
    return post_document_fact(cash, _cash_entries(cash))


@transaction.atomic
def reverse_cash(cash):
    cash = Cash.objects.select_for_update().get(pk=cash.pk)
    return reverse_document_fact(
        cash,
        description=f'冲销现金单据 {cash.doc_no}',
        missing_note='现金单据没有原始过账分录，不能冲销',
        reversed_note='现金单据已冲销',
    )


class CashPostingAdapter:
    """common_doc 注册表适配器：cash complete 时由引擎调用。"""

    def post(self, doc):
        fact = post_cash(doc)
        doc.posted = Posted.POSTED
        doc.posting_note = ''
        doc.period_id = fact.period_id
