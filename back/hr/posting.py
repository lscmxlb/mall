"""薪资过账（M4-7）：借 工资费用 / 贷 应付账款 + 应付职工薪酬（扣减项）。

逐员工：
    借  工资费用（SALARY_EXPENSE）      应发 gross
    贷  应付账款（PAYABLE）            实发 net
    贷  应付职工薪酬（LABOR_COST）      扣减 deductions
"""
from decimal import Decimal

from accounting.engine import Entry, post_external_fact, reverse_document_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import AccountingError, default_schema, resolve_account
from common_doc.doc_status import Posted


def _mark_posted(doc, note=''):
    doc.posted = Posted.POSTED
    doc.posting_note = note
    doc.save(update_fields=['posted', 'posting_note'])


def post_payroll(doc):
    schema = default_schema()
    salary_account = resolve_account(schema, SchemaDefaultAccount.Key.SALARY_EXPENSE)
    payable_account = resolve_account(schema, SchemaDefaultAccount.Key.PAYABLE)
    deduction_account = resolve_account(schema, SchemaDefaultAccount.Key.LABOR_COST)
    entries = []
    for line in doc.lines.select_related('employee', 'payable__partner').order_by('line_no', 'id'):
        gross = Decimal(line.gross or 0)
        if gross <= 0:
            continue
        net = Decimal(line.net_pay or 0)
        deductions = Decimal(line.deductions or 0)
        partner = line.payable.partner if line.payable_id else None
        label = f'{doc.code} {line.employee.username if line.employee_id else ""}'
        entries.append(Entry(
            account=salary_account, debit=gross, description=label,
            partner=partner, source_line_id=line.pk, org=doc.org,
        ))
        if net > 0:
            entries.append(Entry(
                account=payable_account, credit=net, description=label,
                partner=partner, source_line_id=line.pk, org=doc.org,
            ))
        if deductions > 0:
            entries.append(Entry(
                account=deduction_account, credit=deductions, description=label,
                source_line_id=line.pk, org=doc.org,
            ))
    if not entries:
        _mark_posted(doc, '金额为 0，无需过账')
        return None
    post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.code,
        schema=schema, currency=schema.currency, conversion_rate=Decimal('1'),
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=f'薪资计提 {doc.code}（{doc.period}）',
    )
    _mark_posted(doc)
    return doc


def reverse_payroll_fact(doc):
    if doc.posted != Posted.POSTED:
        return None
    try:
        return reverse_document_fact(doc, description=f'冲销 {doc.code}')
    except AccountingError:
        return None


class PayrollPostingAdapter:
    def post(self, doc):
        return post_payroll(doc)
