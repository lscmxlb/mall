"""项目过账（M4-2）：DocProjectIssue / DocTimeExpense。

项目领料（逐行）：
    借  合同履约成本（PROJECT_COST）  行金额
    贷  库存商品（INVENTORY）        行金额

工时费用（汇总）：
    借  合同履约成本（PROJECT_COST）  合计金额
    贷  应付账款（PAYABLE）          合计金额
"""
from decimal import Decimal

from accounting.engine import Entry, post_external_fact, reverse_document_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import AccountingError, default_schema, resolve_account
from common_doc.doc_status import Posted


def _resolve(schema, key):
    return resolve_account(schema, key)


def _mark_posted(doc, note=''):
    doc.posted = Posted.POSTED
    doc.posting_note = note
    doc.save(update_fields=['posted', 'posting_note'])


def post_project_issue(doc):
    schema = default_schema()
    cost_account = _resolve(schema, SchemaDefaultAccount.Key.PROJECT_COST)
    inventory_account = _resolve(schema, SchemaDefaultAccount.Key.INVENTORY)
    entries = []
    total = Decimal('0.00')
    for line in doc.lines.select_related('sku__product').order_by('line_no', 'id'):
        amount = Decimal(line.amount or 0)
        if amount <= 0:
            continue
        total += amount
        entries.append(Entry(
            account=cost_account, debit=amount,
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, quantity=line.quantity,
            source_line_id=line.pk, org=doc.org,
        ))
        entries.append(Entry(
            account=inventory_account, credit=amount,
            description=f'{doc.doc_no} {line.sku.code}',
            product=line.sku.product, quantity=line.quantity,
            source_line_id=line.pk, org=doc.org,
        ))
    if not entries:
        _mark_posted(doc, '金额为 0，无需过账')
        return None
    post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.doc_no,
        schema=schema, currency=schema.currency, conversion_rate=Decimal('1'),
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=f'项目领料 {doc.doc_no}',
    )
    _mark_posted(doc)
    return doc


def post_time_expense(doc):
    schema = default_schema()
    amount = Decimal(doc.total_amount or 0)
    if amount <= 0:
        _mark_posted(doc, '金额为 0，无需过账')
        return doc
    entries = [
        Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.PROJECT_COST),
            debit=amount, description=f'项目工时费用 {doc.doc_no}', org=doc.org,
        ),
        Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.PAYABLE),
            credit=amount, description=f'项目工时费用 {doc.doc_no}', org=doc.org,
        ),
    ]
    post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.doc_no,
        schema=schema, currency=schema.currency, conversion_rate=Decimal('1'),
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=f'项目工时费用 {doc.doc_no}',
    )
    _mark_posted(doc)
    return doc


def _reverse_fact(doc, label):
    if doc.posted != Posted.POSTED:
        return None
    try:
        return reverse_document_fact(doc, description=f'冲销 {doc.doc_no}')
    except AccountingError:
        return None


def reverse_project_issue_fact(doc):
    return _reverse_fact(doc, '项目领料')


def reverse_time_expense_fact(doc):
    return _reverse_fact(doc, '工时费用')


class ProjectIssuePostingAdapter:
    def post(self, doc):
        return post_project_issue(doc)


class TimeExpensePostingAdapter:
    def post(self, doc):
        return post_time_expense(doc)
