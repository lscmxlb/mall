"""预算编制与预算控制（spec §5.8）。

执行口径：`FactLine` 本位币发生额（ACTUAL，排除 `[结转]/[年结]` 派生分录）
按科目自然方向汇总；承诺口径为同期间未过账草稿凭证的金额。
过账时按「实际 + 承诺 + 本次」与预算比较，命中启用预算后按控制模式预警或拦截。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Q, Sum

from common_doc.doc_status import DocStatus

from .models import Budget, BudgetAlert, BudgetLine, Fact, FactLine, JournalLine

ZERO = Decimal('0')
MONEY = Decimal('0.01')
CLOSING_MARKERS = ('[结转]', '[年结]', '[结转冲销]', '[年结冲销]')
SKIP_MARKERS = CLOSING_MARKERS + ('[调汇]', '[分摊]')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _natural(account, debit, credit):
    """科目自然方向发生额：借方科目取借−贷，贷方科目取贷−借。"""
    if account.direction == account.Direction.CREDIT:
        return _money(credit) - _money(debit)
    return _money(debit) - _money(credit)


def _actual_amount(budget, line):
    queryset = FactLine.objects.filter(
        fact__schema=budget.schema,
        fact__posting_type=Fact.PostingType.ACTUAL,
        fact__period__year=budget.year,
        account=line.account,
    )
    if line.period_no:
        queryset = queryset.filter(fact__period__period_no=line.period_no)
    for marker in CLOSING_MARKERS:
        queryset = queryset.exclude(fact__description__startswith=marker)
    if budget.org_id:
        queryset = queryset.filter(
            Q(org_id=budget.org_id) | Q(org__isnull=True, fact__org_id=budget.org_id),
        )
    sums = queryset.aggregate(dr=Sum('amount_acct_dr'), cr=Sum('amount_acct_cr'))
    return _natural(line.account, sums['dr'], sums['cr'])


def _committed_amount(budget, line, exclude_doc_type='', exclude_doc_id=None):
    """承诺：同期间草稿凭证（未过账）按科目自然方向汇总。"""
    queryset = JournalLine.objects.filter(
        journal__schema=budget.schema,
        journal__doc_status=DocStatus.DRAFTED,
        journal__doc_date__year=budget.year,
        account=line.account,
    )
    if exclude_doc_type == 'journal' and exclude_doc_id:
        queryset = queryset.exclude(journal_id=exclude_doc_id)
    if line.period_no:
        queryset = queryset.filter(journal__doc_date__month=line.period_no)
    if budget.org_id:
        queryset = queryset.filter(
            Q(org_id=budget.org_id) | Q(org__isnull=True, journal__org_id=budget.org_id),
        )
    sums = queryset.aggregate(dr=Sum('debit'), cr=Sum('credit'))
    return _natural(line.account, sums['dr'], sums['cr'])


def execution(budget):
    """预算执行：逐科目/期间返回预算、实际、承诺、可用与超支。"""
    rows = []
    totals = {
        'budget': ZERO, 'actual': ZERO, 'committed': ZERO,
        'available': ZERO, 'over': ZERO,
    }
    for line in budget.lines.select_related('account').order_by('account__code', 'period_no'):
        actual = _actual_amount(budget, line)
        committed = _committed_amount(budget, line)
        used = actual + committed
        amount = _money(line.amount)
        available = _money(amount - used)
        over = _money(-available) if available < 0 else ZERO
        totals['budget'] += amount
        totals['actual'] += actual
        totals['committed'] += committed
        totals['available'] += available
        totals['over'] += over
        rows.append({
            'id': line.pk,
            'account_id': line.account_id,
            'account_code': line.account.code,
            'account_name': line.account.name,
            'period_no': line.period_no,
            'budget': f'{amount:.2f}',
            'actual': f'{actual:.2f}',
            'committed': f'{committed:.2f}',
            'available': f'{available:.2f}',
            'over': f'{over:.2f}',
            'used_percent': (
                f'{(used / amount * 100):.2f}' if amount > 0 else '0.00'
            ),
            'exceeded': over > 0,
        })
    return {
        'budget_id': budget.pk,
        'code': budget.code,
        'name': budget.name,
        'year': budget.year,
        'org_id': budget.org_id,
        'org': budget.org.name if budget.org_id else None,
        'control_mode': budget.control_mode,
        'status': budget.status,
        'totals': {key: f'{value:.2f}' for key, value in totals.items()},
        'rows': rows,
    }


def _matching_budgets(schema, date_acct, org_ids):
    queryset = Budget.objects.select_related('org').filter(
        schema=schema, status=Budget.Status.ACTIVE, year=date_acct.year,
    )
    if org_ids:
        queryset = queryset.filter(Q(org__isnull=True) | Q(org_id__in=org_ids))
    return list(queryset.order_by('id'))


def active_budget_exists(schema_id, year):
    if not schema_id or not year:
        return False
    return Budget.objects.filter(
        schema_id=schema_id, year=year, status=Budget.Status.ACTIVE,
    ).exists()


def check_entries(*, schema, date_acct, entries, doc_type='', doc_id=None, doc_no='',
                  description='', default_org=None, conversion_rate=1):
    """把过账 Entry 折算成本位币后做预算校验（供 before_complete 预检）。"""
    rate = Decimal(conversion_rate or 1)
    rows = [
        (
            entry.account,
            entry.org if entry.org is not None else default_org,
            _money(Decimal(entry.debit or 0) * rate),
            _money(Decimal(entry.credit or 0) * rate),
        )
        for entry in entries
    ]
    return check_budget(
        schema=schema, date_acct=date_acct, rows=rows, doc_type=doc_type,
        doc_id=doc_id, doc_no=doc_no, description=description,
    )


@transaction.atomic
def check_budget(*, schema, date_acct, rows, doc_type='', doc_id=None, doc_no='', description=''):
    """过账前预算校验；拦截模式抛错，预警模式留痕并返回警告列表。

    rows: [(account, org, debit_base, credit_base), ...]
    """
    from .services import AccountingError

    if description.startswith(SKIP_MARKERS):
        return []
    rows = [row for row in rows if row[2] or row[3]]
    if not rows:
        return []
    org_ids = {row[1].pk for row in rows if row[1] is not None}
    budgets = _matching_budgets(schema, date_acct, org_ids)
    if not budgets:
        return []
    account_ids = {row[0].pk for row in rows}
    lines = list(
        BudgetLine.objects.select_related('account', 'budget').filter(
            budget__in=budgets,
            account_id__in=account_ids,
            period_no__in=(date_acct.month, 0),
        )
    )
    if not lines:
        return []

    grouped = {}
    for account, org, debit, credit in rows:
        for line in lines:
            if line.account_id != account.pk:
                continue
            if line.budget.org_id and (org is None or org.pk != line.budget.org_id):
                continue
            key = (line.budget_id, line.pk)
            bucket = grouped.setdefault(key, {'line': line, 'amount': ZERO})
            bucket['amount'] += _natural(account, debit, credit)

    alerts = []
    warnings = []
    blocks = []
    for bucket in grouped.values():
        line = bucket['line']
        budget = line.budget
        if budget.control_mode == Budget.Control.OFF:
            continue
        document_amount = _money(bucket['amount'])
        if document_amount <= 0:
            continue
        actual = _actual_amount(budget, line)
        committed = _committed_amount(
            budget, line, exclude_doc_type=doc_type, exclude_doc_id=doc_id,
        )
        amount = _money(line.amount)
        projected = actual + committed + document_amount
        if projected <= amount:
            continue
        over = _money(projected - amount)
        label = f'{budget.code}/{line.account.code}'
        period_label = f'{date_acct.year}-{line.period_no:02d}' if line.period_no else f'{date_acct.year} 全年'
        message = (
            f'{label} {period_label} 预算 {amount:.2f}，实际 {actual:.2f}，'
            f'承诺 {committed:.2f}，本次 {document_amount:.2f}，超支 {over:.2f}'
        )
        if budget.control_mode == Budget.Control.BLOCK:
            blocks.append(message)
            continue
        alerts.append(BudgetAlert(
            budget=budget,
            line=line,
            account=line.account,
            year=date_acct.year,
            period_no=line.period_no,
            budget_amount=amount,
            actual_amount=actual,
            committed_amount=committed,
            document_amount=document_amount,
            over_amount=over,
            control_mode=budget.control_mode,
            doc_type=doc_type,
            doc_id=doc_id,
            doc_no=doc_no or '',
            message=message,
        ))
        warnings.append({
            'budget': budget.code,
            'account': line.account.code,
            'budget_amount': f'{amount:.2f}',
            'over': f'{over:.2f}',
            'message': message,
        })

    if blocks:
        raise AccountingError('预算超支，禁止过账：' + '；'.join(blocks[:5]))
    if alerts:
        if doc_type and doc_id:
            BudgetAlert.objects.filter(doc_type=doc_type, doc_id=doc_id).delete()
        BudgetAlert.objects.bulk_create(alerts)
    return warnings
