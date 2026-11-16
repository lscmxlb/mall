"""期末调汇（spec §5.8）：按期末汇率重估未结清外币应收/应付。

调汇基准是应收/应付上记录的原始折算汇率（`conversion_rate`），因此重复执行
不会叠加：先删除本期 `[调汇]` 凭证及其 Fact，再按最新期末汇率重建。
差额计入账套默认科目「汇兑损益」（`fx_gain_loss`，6604）。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from common_doc.fx import FxError, get_rate

from . import services
from .closing import _post_journal, _remove_existing
from .models import Period, SchemaDefaultAccount
from finance.models import Payable, Receivable

MARKER = '[调汇]'
MONEY = Decimal('0.01')
ZERO = Decimal('0')


def _money(value):
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def _open_items(base_currency):
    """未结清且非本位币的应收/应付。"""
    rows = []
    for model in (Receivable, Payable):
        queryset = (
            model.objects.select_related('currency', 'partner')
            .filter(currency__isnull=False)
            .exclude(currency=base_currency)
            .order_by('id')
        )
        for doc in queryset:
            open_amount = _money(doc.open_amount or ZERO)
            if open_amount > 0:
                rows.append((model, doc, open_amount))
    return rows


def _adjustment(doc, open_amount, base_currency, period):
    original_rate = Decimal(doc.conversion_rate or 1)
    try:
        closing_rate = get_rate(doc.currency, base_currency, rate_date=period.end_date)
    except FxError as exc:
        raise services.AccountingError(
            f'{doc.code} 缺少期末汇率（{doc.currency.code} → {base_currency.code}，'
            f'{period.end_date}）：{exc}'
        ) from exc
    before = _money(open_amount * original_rate)
    after = _money(open_amount * closing_rate)
    return closing_rate, _money(after - before)


@transaction.atomic
def revalue_period(period, operator=None, dry_run=False):
    """重估指定期间外币往来；返回盈亏与调整单数（dry_run 只试算不落库）。"""
    period = Period.objects.select_for_update().get(pk=period.pk)
    if period.status != Period.Status.OPEN:
        raise services.AccountingError('期间已关闭，不能调汇')
    schema = services.default_schema()
    base_currency = schema.currency
    fx_account = services.resolve_account(schema, SchemaDefaultAccount.Key.FX_GAIN_LOSS)

    lines = []
    gain = ZERO
    loss = ZERO
    adjusted = []
    unchanged = []
    for model, doc, open_amount in _open_items(base_currency):
        closing_rate, diff = _adjustment(doc, open_amount, base_currency, period)
        if diff == 0:
            unchanged.append(doc.code)
            continue
        target = services.resolve_account(
            schema,
            SchemaDefaultAccount.Key.RECEIVABLE
            if model is Receivable else SchemaDefaultAccount.Key.PAYABLE,
        )
        label = '应收' if model is Receivable else '应付'
        description = (
            f'期末调汇 {doc.code}（{doc.currency.code} {open_amount} '
            f'@ {closing_rate.normalize()}）'
        )
        rows = []
        if model is Receivable:
            # 汇率上升：应收增加 → 借应收 / 贷汇兑损益（收益）
            if diff > 0:
                gain += diff
                rows.append({'account': target, 'debit': diff})
                rows.append({'account': fx_account, 'credit': diff})
            else:
                loss += -diff
                rows.append({'account': target, 'credit': -diff})
                rows.append({'account': fx_account, 'debit': -diff})
        else:
            # 汇率上升：应付增加 → 贷应付 / 借汇兑损益（损失）
            if diff > 0:
                loss += diff
                rows.append({'account': target, 'credit': diff})
                rows.append({'account': fx_account, 'debit': diff})
            else:
                gain += -diff
                rows.append({'account': target, 'debit': -diff})
                rows.append({'account': fx_account, 'credit': -diff})
        for row in rows:
            row.update({
                'description': description,
                'partner': doc.partner,
                'org': getattr(doc, 'org', None),
            })
        lines.extend(rows)
        adjusted.append({
            'doc_type': model._meta.model_name,
            'doc_id': doc.pk,
            'doc_no': doc.code,
            'label': label,
            'currency': doc.currency.code,
            'open_amount': f'{open_amount:.2f}',
            'original_rate': f'{Decimal(doc.conversion_rate or 1).normalize()}',
            'closing_rate': f'{closing_rate.normalize()}',
            'adjustment': f'{diff:.2f}',
        })

    journal = None
    if not dry_run:
        _remove_existing(schema, period, MARKER)
        if lines:
            journal = _post_journal(
                schema=schema,
                period=period,
                doc_date=period.end_date,
                description=f'{MARKER} {period} 期末调汇',
                lines=lines,
                operator=operator,
            )

    return {
        'period': str(period),
        'date': str(period.end_date),
        'base_currency': base_currency.code,
        'journal_id': journal.pk if journal else None,
        'journal_no': journal.doc_no if journal else None,
        'gain': f'{gain:.2f}',
        'loss': f'{loss:.2f}',
        'net': f'{gain - loss:.2f}',
        'adjusted': adjusted,
        'unchanged': unchanged,
        'dry_run': bool(dry_run),
    }
