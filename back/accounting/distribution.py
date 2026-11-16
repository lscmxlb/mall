"""费用分摊（spec §5.8）：按比例把归集科目余额分摊到目标科目/组织/产品。

分摊凭证以 `[分摊]` 开头、可重复执行：每次先删除旧凭证与 Fact 再重建，
金额由「总额 × 比例」计算，尾差落在最后一行。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from . import services
from .closing import _post_journal
from .models import Distribution, Fact, Journal

MONEY = Decimal('0.01')
ZERO = Decimal('0')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _validate(distribution):
    lines = list(distribution.lines.select_related('account').order_by('line_no', 'id'))
    if not lines:
        raise services.AccountingError('分摊至少需要一行目标明细')
    total = _money(distribution.total_amount)
    if total <= 0:
        raise services.AccountingError('分摊总额必须大于 0')
    percentage_total = ZERO
    for line in lines:
        percentage = Decimal(line.percentage or 0)
        if percentage <= 0:
            raise services.AccountingError(f'第 {line.line_no or line.pk} 行分摊比例必须大于 0')
        if line.account.is_summary:
            raise services.AccountingError(f'目标科目 {line.account.code} 是汇总科目，不能记账')
        if not line.account.is_active:
            raise services.AccountingError(f'目标科目 {line.account.code} 未启用')
        percentage_total += percentage
    if abs(percentage_total - Decimal('100')) > Decimal('0.01'):
        raise services.AccountingError(f'分摊比例合计必须为 100%，当前 {percentage_total}%')
    if distribution.source_account.is_summary:
        raise services.AccountingError(
            f'归集科目 {distribution.source_account.code} 是汇总科目，不能记账',
        )
    return lines, total


def _allocate_amounts(lines, total):
    amounts = [_money(total * Decimal(line.percentage) / Decimal('100')) for line in lines]
    diff = _money(total - sum(amounts, start=ZERO))
    amounts[-1] = _money(amounts[-1] + diff)
    if any(amount < 0 for amount in amounts):
        raise services.AccountingError('分摊金额出现负数，请检查比例设置')
    return amounts


def _marker(distribution):
    return f'[分摊] {distribution.code}'


def _remove_generated(distribution):
    """删除分摊派生数据：既有凭证 + Fact（按外键与描述前缀双保险）。"""
    journal_ids = set()
    if distribution.journal_id:
        journal_ids.add(distribution.journal_id)
    journal_ids.update(
        Journal.objects.filter(
            description__startswith=_marker(distribution),
        ).values_list('id', flat=True)
    )
    if not journal_ids:
        if distribution.journal_id:
            distribution.journal = None
            distribution.save(update_fields=['journal'])
        return 0
    Fact.objects.filter(doc_type='journal', doc_id__in=journal_ids).delete()
    Journal.objects.filter(pk__in=journal_ids).delete()
    distribution.journal = None
    distribution.save(update_fields=['journal'])
    return len(journal_ids)


@transaction.atomic
def execute_distribution(distribution, operator=None):
    """执行/重执行分摊，返回凭证与各行金额。"""
    distribution = Distribution.objects.select_for_update().get(pk=distribution.pk)
    lines, total = _validate(distribution)
    amounts = _allocate_amounts(lines, total)
    for line, amount in zip(lines, amounts):
        line.amount = amount
        line.save(update_fields=['amount'])

    _remove_generated(distribution)
    period = services.period_for_date(distribution.doc_date)
    journal_lines = [{
        'account': distribution.source_account,
        'credit': total,
        'description': f'分摊转出 {distribution.name}',
        'org': distribution.org,
    }]
    for line, amount in zip(lines, amounts):
        journal_lines.append({
            'account': line.account,
            'debit': amount,
            'description': line.note or f'分摊转入 {distribution.name}',
            'org': line.org or distribution.org,
            'product': line.product,
        })
    journal = _post_journal(
        schema=distribution.schema,
        period=period,
        doc_date=distribution.doc_date,
        description=f'{_marker(distribution)} {distribution.name}',
        lines=journal_lines,
        operator=operator,
    )
    distribution.journal = journal
    distribution.period = period
    distribution.status = Distribution.Status.EXECUTED
    distribution.executed_at = timezone.now()
    distribution.save(update_fields=['journal', 'period', 'status', 'executed_at', 'updated_at'])
    return {
        'distribution_id': distribution.pk,
        'code': distribution.code,
        'status': distribution.status,
        'total_amount': f'{total:.2f}',
        'journal_id': journal.pk,
        'journal_no': journal.doc_no,
        'lines': [
            {
                'id': line.pk,
                'account': line.account.code,
                'org_id': line.org_id,
                'product_id': line.product_id,
                'percentage': f'{Decimal(line.percentage):.4f}',
                'amount': f'{amount:.2f}',
            }
            for line, amount in zip(lines, amounts)
        ],
    }


@transaction.atomic
def reset_distribution(distribution):
    """撤销分摊派生凭证，恢复草稿（用于修改比例后重新执行）。"""
    distribution = Distribution.objects.select_for_update().get(pk=distribution.pk)
    removed = _remove_generated(distribution)
    distribution.status = Distribution.Status.DRAFT
    distribution.executed_at = None
    distribution.save(update_fields=['status', 'executed_at', 'updated_at'])
    return {'distribution_id': distribution.pk, 'status': distribution.status, 'removed': removed}
