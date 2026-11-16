"""资产过账（M4-3）。

折旧计提：
    借  折旧费用（DEPRECIATION_EXPENSE）  本期折旧合计
    贷  累计折旧（ACCUMULATED_DEPRECIATION）本期折旧合计

资产处置：
    借  累计折旧（快照）
    借  库存现金（处置收入，若 >0）
    借  资产处置损益（损失，若 <0）
    贷  固定资产（原值快照）
    贷  资产处置损益（收益，若 >0）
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


def post_depreciation_run(doc):
    schema = default_schema()
    amount = Decimal(doc.total_amount or 0)
    if amount <= 0:
        _mark_posted(doc, '金额为 0，无需过账')
        return doc
    entries = [
        Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.DEPRECIATION_EXPENSE),
            debit=amount, description=f'折旧计提 {doc.period}', org=doc.org,
        ),
        Entry(
            account=resolve_account(
                schema, SchemaDefaultAccount.Key.ACCUMULATED_DEPRECIATION),
            credit=amount, description=f'折旧计提 {doc.period}', org=doc.org,
        ),
    ]
    post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.code,
        schema=schema, currency=schema.currency, conversion_rate=Decimal('1'),
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=f'月度折旧计提 {doc.period}',
    )
    _mark_posted(doc)
    return doc


def post_retirement(doc):
    schema = default_schema()
    cost = Decimal(doc.cost_snapshot or 0)
    accumulated = Decimal(doc.accumulated_snapshot or 0)
    proceeds = Decimal(doc.proceeds or 0)
    gain_loss = Decimal(doc.gain_loss or 0)
    entries = []
    if accumulated > 0:
        entries.append(Entry(
            account=resolve_account(
                schema, SchemaDefaultAccount.Key.ACCUMULATED_DEPRECIATION),
            debit=accumulated, description=f'处置转出累计折旧 {doc.code}', org=doc.org,
        ))
    if proceeds > 0:
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.CASH),
            debit=proceeds, description=f'处置收入 {doc.code}', org=doc.org,
        ))
    entries.append(Entry(
        account=resolve_account(schema, SchemaDefaultAccount.Key.FIXED_ASSET),
        credit=cost, description=f'处置转出固定资产 {doc.code}', org=doc.org,
    ))
    if gain_loss > 0:
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.DISPOSAL_GAIN_LOSS),
            credit=gain_loss, description=f'处置收益 {doc.code}', org=doc.org,
        ))
    elif gain_loss < 0:
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.DISPOSAL_GAIN_LOSS),
            debit=-gain_loss, description=f'处置损失 {doc.code}', org=doc.org,
        ))
    post_external_fact(
        doc_type=doc.doc_type, doc_id=doc.pk, doc_no=doc.code,
        schema=schema, currency=schema.currency, conversion_rate=Decimal('1'),
        date_acct=doc.doc_date, entries=entries, org=doc.org,
        created_by=doc.created_by, description=f'资产处置 {doc.asset.code}',
    )
    _mark_posted(doc)
    return doc


def reverse_depreciation_fact(doc):
    if doc.posted != Posted.POSTED:
        return None
    try:
        return reverse_document_fact(doc, description=f'冲销折旧 {doc.code}')
    except AccountingError:
        return None


def reverse_retirement_fact(doc):
    if doc.posted != Posted.POSTED:
        return None
    try:
        return reverse_document_fact(doc, description=f'冲销处置 {doc.code}')
    except AccountingError:
        return None


class AssetDepreciationAdapter:
    def post(self, doc):
        return post_depreciation_run(doc)


class AssetRetirementAdapter:
    def post(self, doc):
        return post_retirement(doc)
