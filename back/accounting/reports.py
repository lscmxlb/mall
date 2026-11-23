"""财务报表（spec §5.9）：试算平衡 / 资产负债表 / 利润表 / 现金流量表。

统一从 FactLine 本位币金额聚合，报表口径与总账一致；净资产类科目按余额方向取正。
现金流量表：直接法按含现金科目的凭证逐行归类，间接法从净利润倒推经营活动净流量并互相勾稽。
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Q, Sum

from .models import (
    Account,
    CashFlowAccountMap,
    CashFlowItem,
    Fact,
    FactLine,
    SchemaDefaultAccount,
)

ZERO = Decimal('0')
CLOSING_PREFIXES = ('[结转]', '[年结]', '[结转冲销]', '[年结冲销]')
CASH_CODE_PREFIXES = ('1001', '1002', '1012')
INVENTORY_PREFIXES = (
    '1401', '1402', '1403', '1404', '1405', '1406', '1407', '1408', '1409',
    '1410', '1411', '1412', '1413', '1414', '1471', '1472',
)
RECEIVABLE_PREFIXES = ('1121', '1122', '1123', '1124', '1125', '1131', '1132', '1221', '1231')
PAYABLE_PREFIXES = (
    '2201', '2202', '2203', '2204', '2211', '2221', '2231', '2232', '2241',
)
DEPRECIATION_PREFIXES = ('1602', '1522', '1607', '1702')
INVESTMENT_INCOME_PREFIXES = ('6111', '6115')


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


# ---------------------------------------------------------------- 现金流量表


def cash_account_ids(schema):
    """识别现金及现金等价物科目：账套默认现金/银行科目 + 1001/1002/1012 科目树。"""
    ids = set(
        SchemaDefaultAccount.objects.filter(
            schema=schema,
            key__in=(
                SchemaDefaultAccount.Key.CASH,
                SchemaDefaultAccount.Key.BANK,
            ),
        ).values_list('account_id', flat=True)
    )
    ids |= set(
        Account.objects.filter(code__regex=r'^(1001|1002|1012)')
        .values_list('id', flat=True)
    )
    return ids


def _fallback_cash_item(account, side, items_by_code):
    """科目未配置映射时按科目类别兜底归类。"""
    atype = account.account_type
    code = account.code or ''
    if atype == Account.Type.REVENUE:
        target = 'CF01' if side == 'cr' else 'CF07'
    elif atype == Account.Type.COST:
        target = 'CF04' if side == 'dr' else 'CF03'
    elif atype == Account.Type.EXPENSE:
        target = 'CF07' if side == 'dr' else 'CF03'
    elif atype == Account.Type.ASSET:
        if code.startswith(('16', '17')) or code.startswith('1521'):
            target = 'CF11' if side == 'dr' else 'CF10'
        elif code.startswith(('11', '15')):
            target = 'CF12' if side == 'dr' else 'CF08'
        elif code.startswith('14'):
            target = 'CF04' if side == 'dr' else 'CF03'
        elif code.startswith('1122') or code.startswith('1121') or code.startswith('1124'):
            target = 'CF07' if side == 'dr' else 'CF01'
        else:
            target = 'CF07' if side == 'dr' else 'CF03'
    elif atype == Account.Type.LIABILITY:
        target = 'CF04' if side == 'dr' else 'CF03'
    elif atype == Account.Type.EQUITY:
        target = 'CF16' if side == 'dr' else 'CF13'
    else:
        target = 'CF07' if side == 'dr' else 'CF03'
    return items_by_code.get(target)


def _cash_balance(schema, as_of, cash_ids, org=None):
    if as_of is None or not cash_ids:
        return ZERO
    sums = _sums(schema, date_to=as_of, org=org)
    total = ZERO
    for account_id in cash_ids:
        row = sums.get(account_id)
        if row:
            total += row['dr'] - row['cr']
    return total


def _balance_adjustment(accounts, opening, closing, prefixes):
    """资产负债类项目变动对经营现金流的调整（减少余额 = 流入）。"""
    total = ZERO
    for account_id, account in accounts.items():
        if not (account.code or '').startswith(prefixes):
            continue
        open_row = opening.get(account_id, {'dr': ZERO, 'cr': ZERO})
        close_row = closing.get(account_id, {'dr': ZERO, 'cr': ZERO})
        delta = (close_row['dr'] - close_row['cr']) - (open_row['dr'] - open_row['cr'])
        total += -delta
    return total


def cash_flow(schema, *, date_from=None, date_to=None, org=None):
    """现金流量表：直接法主表 + 间接法补充 + 期初期末现金勾稽。

    直接法：锁定区间内包含现金科目的实际过账凭证，把非现金分录按科目映射
    归入现金流项目（借方=付现，贷方=收现）；同一凭证内的现金科目互转自然抵消。
    间接法：净利润 + 折旧摊销 - 投资收益/处置损益 + 经营性资产负债变动。
    """
    if date_to is None:
        raise ValueError('现金流量表必须指定截止日期')
    start = date_from or date_to.replace(month=1, day=1)
    before_start = start - timedelta(days=1)

    cash_ids = cash_account_ids(schema)
    line_qs = FactLine.objects.filter(
        fact__schema=schema,
        fact__posting_type=Fact.PostingType.ACTUAL,
        fact__date_acct__gte=start,
        fact__date_acct__lte=date_to,
    )
    if org is not None:
        line_qs = line_qs.filter(org=org)
    cash_fact_ids = list(
        line_qs.filter(account_id__in=cash_ids)
        .values_list('fact_id', flat=True).distinct()
    )
    rows = list(
        line_qs.filter(fact_id__in=cash_fact_ids).values(
            'account_id', 'amount_acct_dr', 'amount_acct_cr',
        )
    ) if cash_fact_ids else []

    account_ids = {row['account_id'] for row in rows}
    accounts = _accounts(account_ids)
    maps = {
        m.account_id: m
        for m in CashFlowAccountMap.objects.filter(account_id__in=account_ids)
        .select_related('debit_item', 'credit_item')
    }
    items = {item.id: item for item in CashFlowItem.objects.all()}
    items_by_code = {item.code: item for item in items.values()}

    totals = {}
    for row in rows:
        account = accounts.get(row['account_id'])
        if account is None or account.id in cash_ids:
            continue
        mapping = maps.get(account.id)
        if row['amount_acct_dr']:
            item = mapping.debit_item if mapping and mapping.debit_item_id else None
            amount = row['amount_acct_dr']
        elif row['amount_acct_cr']:
            item = mapping.credit_item if mapping and mapping.credit_item_id else None
            amount = row['amount_acct_cr']
        else:
            continue
        if item is None:
            item = _fallback_cash_item(
                account, 'dr' if row['amount_acct_dr'] else 'cr', items_by_code,
            )
        if item is None:
            continue
        totals[item.id] = totals.get(item.id, ZERO) + amount

    activities = []
    direct_net = ZERO
    activity_net = {}
    for activity in CashFlowItem.Activity.values:
        item_rows = []
        inflow = ZERO
        outflow = ZERO
        candidates = sorted(
            (item for item in items.values() if item.activity == activity),
            key=lambda item: (item.sort_order, item.code),
        )
        for item in candidates:
            amount = totals.get(item.id, ZERO)
            if amount == 0:
                continue
            item_rows.append({
                'code': item.code,
                'name': item.name,
                'direction': item.direction,
                'direction_display': item.get_direction_display(),
                'amount': _money(amount),
            })
            if item.direction == CashFlowItem.Direction.IN:
                inflow += amount
            else:
                outflow += amount
        net = inflow - outflow
        activity_net[activity] = net
        direct_net += net
        activities.append({
            'code': activity,
            'name': CashFlowItem.Activity(activity).label,
            'items': item_rows,
            'inflow': _money(inflow),
            'outflow': _money(outflow),
            'net': _money(net),
        })

    opening_cash = _cash_balance(schema, before_start, cash_ids, org=org)
    closing_cash = _cash_balance(schema, date_to, cash_ids, org=org)
    cash_delta = closing_cash - opening_cash

    # ------------------------------------------------------------ 间接法
    period = _sums(schema, date_from=start, date_to=date_to, org=org, exclude_closing=True)
    cumulative_open = _sums(schema, date_to=before_start, org=org, exclude_closing=True)
    cumulative_close = _sums(schema, date_to=date_to, org=org, exclude_closing=True)
    all_accounts = _accounts(set(period) | set(cumulative_open) | set(cumulative_close))

    net_profit = ZERO
    depreciation = ZERO
    investment_income = ZERO
    for account_id, account in all_accounts.items():
        row = period.get(account_id)
        if row is not None:
            net = row['dr'] - row['cr']
            if account.account_type == Account.Type.REVENUE:
                net_profit += -net
            elif account.account_type == Account.Type.EXPENSE:
                net_profit += -net
        if (account.code or '').startswith(DEPRECIATION_PREFIXES):
            acc_row = period.get(account_id)
            if acc_row is not None:
                depreciation += acc_row['cr'] - acc_row['dr']
        if (account.code or '').startswith(INVESTMENT_INCOME_PREFIXES):
            acc_row = period.get(account_id)
            if acc_row is not None:
                investment_income += acc_row['dr'] - acc_row['cr']

    receivable_adj = _balance_adjustment(
        all_accounts, cumulative_open, cumulative_close, RECEIVABLE_PREFIXES,
    )
    inventory_adj = _balance_adjustment(
        all_accounts, cumulative_open, cumulative_close, INVENTORY_PREFIXES,
    )
    payable_adj = _balance_adjustment(
        all_accounts, cumulative_open, cumulative_close, PAYABLE_PREFIXES,
    )
    indirect_net = (
        net_profit + depreciation + investment_income
        + receivable_adj + inventory_adj + payable_adj
    )
    direct_operating = activity_net.get(CashFlowItem.Activity.OPERATING, ZERO)
    matched = abs(indirect_net - direct_operating) < Decimal('0.01')

    return {
        'date_from': start.isoformat(),
        'date_to': date_to.isoformat(),
        'direct': {
            'activities': activities,
            'net_change': _money(direct_net),
        },
        'reconciliation': {
            'opening_cash': _money(opening_cash),
            'closing_cash': _money(closing_cash),
            'cash_delta': _money(cash_delta),
            'net_change': _money(direct_net),
            'difference': _money(cash_delta - direct_net),
            'balanced': abs(cash_delta - direct_net) < Decimal('0.01'),
        },
        'indirect': {
            'net_profit': _money(net_profit),
            'adjustments': [
                {'name': '加：折旧与摊销', 'amount': _money(depreciation)},
                {'name': '减：投资收益及处置损益', 'amount': _money(investment_income)},
                {'name': '经营性应收项目的减少（增加以“-”号填列）', 'amount': _money(receivable_adj)},
                {'name': '存货的减少（增加以“-”号填列）', 'amount': _money(inventory_adj)},
                {'name': '经营性应付项目的增加（减少以“-”号填列）', 'amount': _money(payable_adj)},
            ],
            'operating_net': _money(indirect_net),
            'direct_operating_net': _money(direct_operating),
            'matched': matched,
        },
    }
