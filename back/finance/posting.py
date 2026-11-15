"""收付款 / 核销过账适配器（spec §5.5）：统一 Payment 与手工 Allocation。"""
from decimal import Decimal

from django.db import transaction

from accounting.engine import Entry, post_document_fact, reverse_document_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import resolve_account
from common_doc.doc_status import Posted

from .models import Allocation, Payment, validate_allocation, validate_payment


def _settlement_account(payment):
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
