"""财务报表（spec §5.9）：试算平衡 / 资产负债表 / 利润表。

统一从 FactLine 本位币金额聚合，报表口径与总账一致；净资产类科目按余额方向取正。
"""
from decimal import Decimal

from django.db.models import Q, Sum

from .models import Account, Fact, FactLine

ZERO = Decimal('0')
CLOSING_PREFIXES = ('[结转]', '[年结]', '[结转冲销]', '[年结冲销]')


def _money(value):
    return f'{(value or ZERO):.2f}'


def _sums(schema, *, date_from=None, date_to=None, org=None, exclude_closing=False):
    """按科目汇总借贷发生额：{account_id: {'dr': Decimal, 'cr': Decimal}}。"""
    qs = FactLine.objects.filter(
        fact__schema=schema, fact__posting_type=Fact.PostingType.ACTUAL,
    )
    if exclude_closing:
        marker = Q()
        for prefix in CLOSING_PREFIXES:
            marker |= Q(fact__description__startswith=prefix)
        qs = qs.exclude(marker)
    if date_from is not None:
        qs = qs.filter(fact__date_acct__gte=date_from)
    if date_to is not None:
        qs = qs.filter(fact__date_acct__lte=date_to)
    if org is not None:
        qs = qs.filter(org=org)
    rows = qs.values('account_id').annotate(
        dr=Sum('amount_acct_dr'), cr=Sum('amount_acct_cr'),
    )
    return {
        row['account_id']: {'dr': row['dr'] or ZERO, 'cr': row['cr'] or ZERO}
        for row in rows
    }


def _accounts(ids=None):
    qs = Account.objects.all()
    if ids is not None:
        qs = qs.filter(id__in=ids)
    return {a.id: a for a in qs.order_by('code')}


def _merge_sums(*maps):
    result = {}
    for mapping in maps:
        for account_id, sums in mapping.items():
            row = result.setdefault(account_id, {'dr': ZERO, 'cr': ZERO})
            row['dr'] += sums['dr']
            row['cr'] += sums['cr']
    return result


def trial_balance(schema, *, date_from=None, date_to=None, org=None):
    """试算平衡表：期初/本期/期末的借贷发生额与余额，并返回是否平衡。"""
    if date_from is not None:
        before = _sums(schema, date_to=None, org=org)
        period = _sums(schema, date_from=date_from, date_to=date_to, org=org)
        # 期初 = 全量 - 本期，避免重复扫描
        opening = {}
        for account_id, sums in before.items():
            period_row = period.get(account_id, {'dr': ZERO, 'cr': ZERO})
            opening[account_id] = {
                'dr': sums['dr'] - period_row['dr'],
                'cr': sums['cr'] - period_row['cr'],
            }
    else:
        opening = {}
        period = _sums(schema, date_to=date_to, org=org)

    ids = set(opening) | set(period)
    accounts = _accounts(ids)
    rows = []
    totals = {
        'opening_debit': ZERO, 'opening_credit': ZERO,
        'period_debit': ZERO, 'period_credit': ZERO,
        'closing_debit': ZERO, 'closing_credit': ZERO,
    }
    for account_id, account in accounts.items():
        open_row = opening.get(account_id, {'dr': ZERO, 'cr': ZERO})
        period_row = period.get(account_id, {'dr': ZERO, 'cr': ZERO})
        opening_net = open_row['dr'] - open_row['cr']
        closing_net = opening_net + period_row['dr'] - period_row['cr']
        if opening_net == 0 and period_row['dr'] == 0 and period_row['cr'] == 0:
            continue
        row = {
            'account_id': account.id,
            'code': account.code,
            'name': account.name,
            'account_type': account.account_type,
            'account_type_display': account.get_account_type_display(),
            'direction': account.direction,
            'direction_display': account.get_direction_display(),
            'opening_debit': _money(max(opening_net, ZERO)),
            'opening_credit': _money(max(-opening_net, ZERO)),
            'period_debit': _money(period_row['dr']),
            'period_credit': _money(period_row['cr']),
            'closing_debit': _money(max(closing_net, ZERO)),
            'closing_credit': _money(max(-closing_net, ZERO)),
        }
        rows.append(row)
        for field in ('opening', 'closing'):
            totals[f'{field}_debit'] += Decimal(row[f'{field}_debit'])
            totals[f'{field}_credit'] += Decimal(row[f'{field}_credit'])
        totals['period_debit'] += period_row['dr']
        totals['period_credit'] += period_row['cr']

    return {
        'date_from': date_from.isoformat() if date_from else None,
        'date_to': date_to.isoformat() if date_to else None,
        'rows': rows,
        'totals': {key: _money(value) for key, value in totals.items()},
        'balanced': (
            totals['opening_debit'] == totals['opening_credit']
            and totals['period_debit'] == totals['period_credit']
            and totals['closing_debit'] == totals['closing_credit']
        ),
    }


def _section(accounts, cumulative, account_types, *, negate=False):
    rows = []
    total = ZERO
    for account_id, account in accounts.items():
        if account.account_type not in account_types:
            continue
        sums = cumulative.get(account_id)
        if sums is None:
            continue
        net = sums['dr'] - sums['cr']
        amount = -net if negate else net
        if amount == 0:
            continue
        rows.append({
            'account_id': account.id,
            'code': account.code,
            'name': account.name,
            'account_type': account.account_type,
            'account_type_display': account.get_account_type_display(),
            'amount': _money(amount),
        })
        total += amount
    return rows, total


def balance_sheet(schema, as_of, *, org=None):
    """资产负债表：资产 = 负债 + 权益（含未结转损益）。"""
    cumulative = _sums(schema, date_to=as_of, org=org, exclude_closing=True)
    accounts = _accounts(set(cumulative))
    assets, asset_total = _section(
        accounts, cumulative, {Account.Type.ASSET, Account.Type.COST},
    )
    liabilities, liability_total = _section(
        accounts, cumulative, {Account.Type.LIABILITY}, negate=True,
    )
    equity, equity_total = _section(
        accounts, cumulative, {Account.Type.EQUITY}, negate=True,
    )
    revenue, revenue_total = _section(
        accounts, cumulative, {Account.Type.REVENUE}, negate=True,
    )
    expense, expense_total = _section(
        accounts, cumulative, {Account.Type.EXPENSE},
    )
    net_profit = revenue_total - expense_total
    if net_profit != 0:
        equity = equity + [{
            'account_id': None,
            'code': '',
            'name': '本年利润（未结转）',
            'account_type': Account.Type.EQUITY,
            'account_type_display': Account.Type.EQUITY.label,
            'amount': _money(net_profit),
        }]
        equity_total += net_profit
    difference = asset_total - (liability_total + equity_total)
    return {
        'as_of': as_of.isoformat(),
        'assets': assets,
        'liabilities': liabilities,
        'equity': equity,
        'income_summary': {
            'revenue': _money(revenue_total),
            'expense': _money(expense_total),
            'net_profit': _money(net_profit),
        },
        'totals': {
            'assets': _money(asset_total),
            'liabilities': _money(liability_total),
            'equity': _money(equity_total),
            'liabilities_equity': _money(liability_total + equity_total),
        },
        'difference': _money(difference),
        'balanced': difference == 0,
    }


def income_statement(schema, *, date_from=None, date_to=None, org=None):
    """利润表：收入 - 费用 = 净利润。"""
    period = _sums(
        schema, date_from=date_from, date_to=date_to, org=org, exclude_closing=True,
    )
    accounts = _accounts(set(period))
    revenue, revenue_total = _section(
        accounts, period, {Account.Type.REVENUE}, negate=True,
    )
    expense, expense_total = _section(
        accounts, period, {Account.Type.EXPENSE},
    )
    return {
        'date_from': date_from.isoformat() if date_from else None,
        'date_to': date_to.isoformat() if date_to else None,
        'revenue': revenue,
        'expense': expense,
        'totals': {
            'revenue': _money(revenue_total),
            'expense': _money(expense_total),
            'net_profit': _money(revenue_total - expense_total),
        },
    }
