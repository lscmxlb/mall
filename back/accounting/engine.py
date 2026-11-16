"""通用过账引擎（spec §5.4）：适配器产出 Entry，引擎统一校验/折算/落 Fact。

三级补平：来源平衡（源币借贷）→ 段值平衡（组织段各自平衡）→ 科目平衡（落库前本位币平衡）。
折算尾差落在同组织同侧金额最大的行，保证每个组织段分摊后仍严格平衡。
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from common_doc.doc_status import Posted

from .budget import check_budget
from .models import Fact, FactLine
from .services import AccountingError, period_is_open

MONEY = Decimal('0.01')


def money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


@dataclass
class Entry:
    """一条待过账分录：单边金额，带段值与来源行。"""

    account: object
    debit: Decimal = Decimal('0')
    credit: Decimal = Decimal('0')
    description: str = ''
    partner: object = None
    product: object = None
    org: object = None
    quantity: Decimal = Decimal('0')
    source_line_id: int | None = None


def _segment_org(entry, default_org):
    return entry.org if entry.org is not None else default_org


def _segment_key(org):
    return getattr(org, 'pk', None)


def validate_entries(entries, default_org=None):
    """来源平衡 + 段值平衡 + 科目有效；返回取值为 Decimal('0.01') 精度的分录列表。"""
    entries = list(entries)
    if not entries:
        raise AccountingError('过账分录不能为空')
    total_debit = Decimal('0')
    total_credit = Decimal('0')
    segments = {}
    for index, entry in enumerate(entries, start=1):
        if entry.account is None:
            raise AccountingError(f'第 {index} 行缺少会计科目')
        debit = money(entry.debit)
        credit = money(entry.credit)
        if debit < 0 or credit < 0:
            raise AccountingError(f'第 {index} 行金额不能为负数')
        if debit > 0 and credit > 0:
            raise AccountingError(f'第 {index} 行不能同时借记和贷记')
        if entry.account.is_summary:
            raise AccountingError(f'科目 {entry.account.code} 是汇总科目，不能直接记账')
        if not entry.account.is_active:
            raise AccountingError(f'科目 {entry.account.code} 未启用，不能记账')
        entry.debit, entry.credit = debit, credit
        total_debit += debit
        total_credit += credit
        key = _segment_key(_segment_org(entry, default_org))
        bucket = segments.setdefault(key, [Decimal('0'), Decimal('0')])
        bucket[0] += debit
        bucket[1] += credit
    if total_debit <= 0:
        raise AccountingError('过账分录金额必须大于 0')
    if total_debit != total_credit:
        raise AccountingError(f'借贷不平衡：借方 {total_debit} ≠ 贷方 {total_credit}')
    for key, (debit, credit) in segments.items():
        if debit != credit:
            label = f'组织 #{key}' if key else '未归属组织'
            raise AccountingError(f'组织段不平衡（{label}）：借方 {debit} ≠ 贷方 {credit}')
    return entries


def _base_rows(entries, rate, default_org):
    """源币折算本位币；尾差按组织段吸收到同侧金额最大的行。"""
    rows = [[money(entry.debit * rate), money(entry.credit * rate)] for entry in entries]
    groups = {}
    for index, entry in enumerate(entries):
        groups.setdefault(_segment_key(_segment_org(entry, default_org)), []).append(index)
    for indexes in groups.values():
        diff = sum(rows[i][0] for i in indexes) - sum(rows[i][1] for i in indexes)
        if not diff:
            continue
        side = 0 if diff > 0 else 1
        candidates = [i for i in indexes if rows[i][side] > 0]
        if not candidates:
            raise AccountingError('外币折算后借贷不平衡')
        target = max(candidates, key=lambda i: rows[i][side])
        rows[target][side] = money(rows[target][side] - abs(diff))
        if rows[target][side] < 0:
            raise AccountingError('外币折算尾差无法补平')
    total_debit = sum(row[0] for row in rows)
    total_credit = sum(row[1] for row in rows)
    if total_debit != total_credit:
        raise AccountingError('外币折算后借贷不平衡')
    return rows


@transaction.atomic
def post_external_fact(*, doc_type, doc_id, doc_no, schema, currency, conversion_rate,
                       date_acct, entries, org=None, created_by=None, description=''):
    """无 DocumentModel 的源单据（如商城订单）直接落 Fact；同样幂等重建。"""
    if schema is None or currency is None:
        raise AccountingError('单据缺少会计方案或币种，不能过账')
    if currency.pk == schema.currency_id:
        rate = Decimal('1')
    else:
        rate = Decimal(conversion_rate or 0)
        if rate <= 0:
            raise AccountingError('外币单据必须填写大于 0 的折算汇率')

    entries = validate_entries(entries, default_org=org)
    period = period_is_open(date_acct, doc_type)
    base_rows = _base_rows(entries, rate, org)

    Fact.objects.filter(
        doc_type=doc_type, doc_id=doc_id, schema=schema,
        posting_type=Fact.PostingType.ACTUAL, kind=Fact.Kind.ORIGINAL,
    ).delete()
    check_budget(
        schema=schema,
        date_acct=date_acct,
        rows=[
            (entry.account, _segment_org(entry, org), base_rows[index][0], base_rows[index][1])
            for index, entry in enumerate(entries)
        ],
        doc_type=doc_type,
        doc_id=doc_id,
        doc_no=doc_no,
        description=description or '',
    )
    fact = Fact.objects.create(
        doc_type=doc_type,
        doc_id=doc_id,
        doc_no=doc_no,
        schema=schema,
        posting_type=Fact.PostingType.ACTUAL,
        kind=Fact.Kind.ORIGINAL,
        date_acct=date_acct,
        period=period,
        currency=currency,
        conversion_rate=rate,
        description=description,
        org=org,
        created_by=created_by,
    )
    FactLine.objects.bulk_create([
        FactLine(
            fact=fact,
            line_no=index + 1,
            account=entry.account,
            description=entry.description,
            amount_source_dr=entry.debit,
            amount_source_cr=entry.credit,
            amount_acct_dr=base_rows[index][0],
            amount_acct_cr=base_rows[index][1],
            quantity=entry.quantity,
            partner=entry.partner,
            product=entry.product,
            org=_segment_org(entry, org),
            source_line_id=entry.source_line_id,
        )
        for index, entry in enumerate(entries)
    ])
    return fact


@transaction.atomic
def post_document_fact(doc, entries, *, date_acct=None, description=None, org=None):
    """校验并生成原始过账分录；重复调用幂等（先删旧 Fact 再重建）。"""
    locked = type(doc).objects.select_for_update().get(pk=doc.pk)
    schema = getattr(locked, 'schema', None)
    currency = getattr(locked, 'currency', None)
    if schema is None or currency is None:
        raise AccountingError('单据缺少会计方案或币种，不能过账')

    doc_org = org if org is not None else getattr(locked, 'org', None)
    date_acct = date_acct or locked.doc_date
    if description is None:
        description = getattr(locked, 'description', '')

    fact = post_external_fact(
        doc_type=locked.doc_type,
        doc_id=locked.pk,
        doc_no=locked.doc_no,
        schema=schema,
        currency=currency,
        conversion_rate=getattr(locked, 'conversion_rate', None),
        date_acct=date_acct,
        entries=entries,
        org=doc_org,
        created_by=getattr(locked, 'created_by', None),
        description=description,
    )

    locked.posted = Posted.POSTED
    locked.posting_note = ''
    locked.period = fact.period
    locked.save(update_fields=['posted', 'posting_note', 'period'])
    doc.posted = Posted.POSTED
    doc.posting_note = ''
    doc.period_id = fact.period_id
    return fact


@transaction.atomic
def reverse_external_fact(*, doc_type, doc_id, date_acct=None, description=''):
    """无 DocumentModel 的源单据冲销：生成借贷对调的 reversal Fact。"""
    original = Fact.objects.filter(
        doc_type=doc_type, doc_id=doc_id, kind=Fact.Kind.ORIGINAL,
    ).first()
    if original is None:
        raise AccountingError('单据没有原始过账分录，不能冲销')
    if Fact.objects.filter(
        doc_type=doc_type, doc_id=doc_id, kind=Fact.Kind.REVERSAL,
    ).exists():
        raise AccountingError('单据已冲销')

    today = date_acct or timezone.localdate()
    period = period_is_open(today, doc_type)
    reversal = Fact.objects.create(
        doc_type=doc_type,
        doc_id=doc_id,
        doc_no=original.doc_no,
        schema=original.schema,
        posting_type=original.posting_type,
        kind=Fact.Kind.REVERSAL,
        reversal_of=original,
        date_acct=today,
        period=period,
        currency=original.currency,
        conversion_rate=original.conversion_rate,
        description=description or f'冲销 {original.doc_no}',
        org=original.org,
        created_by=original.created_by,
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
            quantity=line.quantity,
            partner=line.partner,
            product=line.product,
            org=line.org,
            source_line_id=line.source_line_id,
        )
        for line in original.lines.all()
    ])
    return reversal


@transaction.atomic
def reverse_document_fact(doc, *, description=None, missing_note='单据没有原始过账分录，不能冲销',
                          reversed_note='单据已冲销'):
    """生成借贷对调的 reversal Fact，记账日期取当前日期。"""
    locked = type(doc).objects.select_for_update().get(pk=doc.pk)
    original = Fact.objects.filter(
        doc_type=locked.doc_type, doc_id=locked.pk, kind=Fact.Kind.ORIGINAL,
    ).first()
    if original is None:
        raise AccountingError(missing_note)
    if Fact.objects.filter(
        doc_type=locked.doc_type, doc_id=locked.pk, kind=Fact.Kind.REVERSAL,
    ).exists():
        raise AccountingError(reversed_note)

    reversal = reverse_external_fact(
        doc_type=locked.doc_type,
        doc_id=locked.pk,
        description=description or f'冲销 {locked.doc_no}',
    )
    return reversal
