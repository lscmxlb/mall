"""期末结账 / 年结（spec §5.10）：试算校验 + 损益结转 + 年结转入未分配利润。"""
from decimal import Decimal

from django.db import transaction

from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from core.services import next_number

from . import reports, services
from .models import Account, Fact, Invoice, Journal, JournalLine, Period, SchemaDefaultAccount

ZERO = Decimal('0')


def _money(value):
    return Decimal(value).quantize(Decimal('0.01'))


def _drafted_documents(period):
    """关期前检查：期间内不允许存在草稿状态的财务单据。"""
    from finance.models import Allocation, Cash, Payment

    drafted = []
    for model, label in (
        (Journal, '凭证'),
        (Invoice, '发票'),
        (Payment, '收付款'),
        (Allocation, '核销单'),
        (Cash, '现金单据'),
    ):
        count = model.objects.filter(
            doc_status=DocStatus.DRAFTED,
            doc_date__gte=period.start_date,
            doc_date__lte=period.end_date,
        ).count()
        if count:
            drafted.append(f'{label} {count} 张')
    return drafted


def _post_journal(*, schema, period, doc_date, description, lines, operator,
                  currency=None, conversion_rate=1):
    journal = Journal.objects.create(
        doc_no=next_number('journal'),
        doc_date=doc_date,
        period=period,
        schema=schema,
        currency=currency or schema.currency,
        conversion_rate=conversion_rate or 1,
        description=description,
        created_by=operator,
    )
    JournalLine.objects.bulk_create([
        JournalLine(
            journal=journal,
            line_no=index + 1,
            account=row['account'],
            description=row.get('description', ''),
            debit=_money(row.get('debit') or ZERO),
            credit=_money(row.get('credit') or ZERO),
            partner=row.get('partner'),
            product=row.get('product'),
            org=row.get('org'),
        )
        for index, row in enumerate(lines)
    ])
    return apply_action(journal, DocAction.COMPLETE, operator=operator)


def _remove_existing(schema, period, marker):
    """重开后再结账：删除旧结账凭证及其分录（派生数据可重建），保证期间发生额干净。"""
    existing = Journal.objects.filter(
        schema=schema, period=period, description__startswith=marker,
    )
    for journal in existing:
        Fact.objects.filter(doc_type='journal', doc_id=journal.pk).delete()
        journal.delete()


def _income_summary_lines(schema, period):
    sums = reports._sums(
        schema, date_from=period.start_date, date_to=period.end_date,
    )
    accounts = {a.id: a for a in Account.objects.filter(id__in=sums.keys())}
    profit = services.resolve_account(schema, SchemaDefaultAccount.Key.CURRENT_YEAR_PROFIT)
    lines = []
    revenue_total = ZERO
    expense_total = ZERO
    for account_id, row in sums.items():
        account = accounts.get(account_id)
        if account is None:
            continue
        if account.account_type == Account.Type.REVENUE:
            net = row['cr'] - row['dr']
            revenue_total += net
            if net > 0:
                lines.append({'account': account, 'debit': net, 'description': '结转收入'})
            elif net < 0:
                lines.append({'account': account, 'credit': -net, 'description': '结转收入'})
        elif account.account_type == Account.Type.EXPENSE:
            net = row['dr'] - row['cr']
            expense_total += net
            if net > 0:
                lines.append({'account': account, 'credit': net, 'description': '结转费用'})
            elif net < 0:
                lines.append({'account': account, 'debit': -net, 'description': '结转费用'})
    profit_amount = _money(revenue_total - expense_total)
    if profit_amount > 0:
        lines.append({'account': profit, 'credit': profit_amount, 'description': '本年利润'})
    elif profit_amount < 0:
        lines.append({'account': profit, 'debit': -profit_amount, 'description': '本年利润'})
    return lines, revenue_total, expense_total, profit_amount


def _prepare_period(period, schema, operator):
    """校验并生成（或重建）本期损益结转凭证，不改变期间状态。"""
    trial = reports.trial_balance(
        schema, date_from=period.start_date, date_to=period.end_date,
    )
    if not trial['balanced']:
        raise services.AccountingError('试算不平衡，不能结账')
    drafted = _drafted_documents(period)
    if drafted:
        raise services.AccountingError('存在未完成单据：' + '、'.join(drafted))
    _remove_existing(schema, period, '[结转]')
    lines, revenue_total, expense_total, profit = _income_summary_lines(schema, period)
    journal = None
    if lines:
        journal = _post_journal(
            schema=schema,
            period=period,
            doc_date=period.end_date,
            description=f'[结转] {period} 损益结转',
            lines=lines,
            operator=operator,
        )
    return {
        'period': str(period),
        'journal_id': journal.pk if journal else None,
        'journal_no': journal.doc_no if journal else None,
        'revenue': f'{revenue_total:.2f}',
        'expense': f'{expense_total:.2f}',
        'profit': f'{profit:.2f}',
    }


@transaction.atomic
def close_period_with_checks(period, operator=None):
    """试算校验 + 草稿检查 + 损益结转 + 关期。"""
    period = Period.objects.select_for_update().get(pk=period.pk)
    if period.status == Period.Status.PERMANENTLY_CLOSED:
        raise services.AccountingError('期间已永久关闭')
    if period.status == Period.Status.CLOSED:
        raise services.AccountingError('期间已关闭')
    schema = services.default_schema()
    from . import fx_revaluation

    fx_result = fx_revaluation.revalue_period(period, operator=operator)
    result = _prepare_period(period, schema, operator)
    services.close_period(period)
    result.update({
        'status': period.status,
        'balanced': True,
        'fx_revaluation': {
            'journal_no': fx_result['journal_no'],
            'gain': fx_result['gain'],
            'loss': fx_result['loss'],
            'adjusted': len(fx_result['adjusted']),
        },
    })
    return result


def _post_year_end_transfer(schema, period, operator):
    """本年利润 → 未分配利润。"""
    profit_account = services.resolve_account(
        schema, SchemaDefaultAccount.Key.CURRENT_YEAR_PROFIT,
    )
    retained = services.resolve_account(
        schema, SchemaDefaultAccount.Key.RETAINED_EARNINGS,
    )
    sums = reports._sums(schema, date_to=period.end_date).get(profit_account.id)
    net = ZERO if sums is None else sums['cr'] - sums['dr']
    if net == 0:
        return None
    if net > 0:
        lines = [
            {'account': profit_account, 'debit': net, 'description': '本年利润转入'},
            {'account': retained, 'credit': net, 'description': '本年利润转入'},
        ]
    else:
        lines = [
            {'account': profit_account, 'credit': -net, 'description': '本年亏损转入'},
            {'account': retained, 'debit': -net, 'description': '本年亏损转入'},
        ]
    return _post_journal(
        schema=schema,
        period=period,
        doc_date=period.end_date,
        description=f'[年结] {period.year} 本年利润转入未分配利润',
        lines=lines,
        operator=operator,
    )


@transaction.atomic
def year_end_close(year, operator=None):
    """年结：逐月损益结转 + 12 月本年利润转未分配利润 + 生成下年度期间。"""
    schema = services.default_schema()
    services.ensure_year_periods(year)
    periods = list(Period.objects.filter(year=year).order_by('period_no'))
    if len(periods) != 12:
        raise services.AccountingError('年度期间不完整，请先生成 12 个期间')

    closed = []
    for period in periods[:11]:
        if period.status != Period.Status.OPEN:
            continue
        result = close_period_with_checks(period, operator=operator)
        closed.append(result)

    december = Period.objects.select_for_update().get(pk=periods[11].pk)
    year_end_journal = None
    if december.status == Period.Status.PERMANENTLY_CLOSED:
        raise services.AccountingError('12 月已永久关闭，无法完成年结')
    if december.status == Period.Status.CLOSED:
        existing = Journal.objects.filter(
            schema=schema,
            period=december,
            description__startswith='[年结]',
            doc_status__in=(DocStatus.COMPLETED, DocStatus.CLOSED),
        ).first()
        if existing is None:
            raise services.AccountingError('12 月已关闭但缺少年结分录，请先重开 12 月')
        year_end_journal = existing
    else:
        from . import fx_revaluation

        fx_revaluation.revalue_period(december, operator=operator)
        monthly = _prepare_period(december, schema, operator)
        _remove_existing(schema, december, '[年结]')
        year_end_journal = _post_year_end_transfer(schema, december, operator)
        services.close_period(december)
        monthly.update({'status': december.status})
        closed.append(monthly)

    next_periods = services.ensure_year_periods(year + 1)
    trial = reports.trial_balance(
        schema, date_from=None, date_to=periods[11].end_date,
    )
    if not trial['balanced']:
        raise services.AccountingError('年结后试算不平衡')
    return {
        'year': year,
        'closed': closed,
        'year_end_journal_id': year_end_journal.pk if year_end_journal else None,
        'year_end_journal_no': year_end_journal.doc_no if year_end_journal else None,
        'next_year_periods': len(next_periods),
        'balanced': True,
    }
