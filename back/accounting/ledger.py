"""总账/明细账查询（spec §5.3）：一律从 FactLine 聚合，支持穿透到源单据。"""
from decimal import Decimal

from django.db.models import Sum

from .models import Account, Fact, FactLine


def _decimal(value):
    return value if value is not None else Decimal('0')


def _fmt(value):
    return f'{_decimal(value):.2f}'


def _base_queryset(schema, *, date_from=None, date_to=None, org=None, partner=None,
                   product=None, posting_type=None, account=None, account_code=None):
    qs = FactLine.objects.filter(fact__schema=schema)
    if date_from is not None:
        qs = qs.filter(fact__date_acct__gte=date_from)
    if date_to is not None:
        qs = qs.filter(fact__date_acct__lte=date_to)
    if org is not None:
        qs = qs.filter(org=org)
    if partner is not None:
        qs = qs.filter(partner=partner)
    if product is not None:
        qs = qs.filter(product=product)
    if posting_type:
        qs = qs.filter(fact__posting_type=posting_type)
    if account is not None:
        qs = qs.filter(account=account)
    if account_code:
        qs = qs.filter(account__code__startswith=account_code)
    return qs


def _sum_rows(qs, field):
    rows = qs.values('account_id').annotate(total=Sum(field))
    return {row['account_id']: _decimal(row['total']) for row in rows}


def ledger_summary(schema, *, date_from=None, date_to=None, org=None, partner=None,
                   product=None, posting_type=None, account=None, account_code=None,
                   include_zero=False):
    """科目余额表：期初（正常余额方向为正）+ 本期借贷 + 期末。"""
    base = _base_queryset(
        schema, date_from=date_from, date_to=date_to, org=org, partner=partner,
        product=product, posting_type=posting_type, account=account,
        account_code=account_code,
    )
    period_qs = base
    if date_from is None:
        opening_qs = FactLine.objects.none()
    else:
        opening_qs = _base_queryset(
            schema, date_to=None, org=org, partner=partner, product=product,
            posting_type=posting_type, account=account, account_code=account_code,
        ).filter(fact__date_acct__lt=date_from)

    opening_dr = _sum_rows(opening_qs, 'amount_acct_dr')
    opening_cr = _sum_rows(opening_qs, 'amount_acct_cr')
    period_dr = _sum_rows(period_qs, 'amount_acct_dr')
    period_cr = _sum_rows(period_qs, 'amount_acct_cr')

    account_ids = set(opening_dr) | set(opening_cr) | set(period_dr) | set(period_cr)
    accounts_qs = Account.objects.filter(id__in=account_ids) if not include_zero else Account.objects.all()
    if account is not None:
        accounts_qs = accounts_qs.filter(id=account.id)
    if account_code:
        accounts_qs = accounts_qs.filter(code__startswith=account_code)
    accounts = {row.id: row for row in accounts_qs.order_by('code')}

    results = []
    for pk, row in accounts.items():
        dr_open = opening_dr.get(pk, Decimal('0'))
        cr_open = opening_cr.get(pk, Decimal('0'))
        debit = period_dr.get(pk, Decimal('0'))
        credit = period_cr.get(pk, Decimal('0'))
        is_credit = row.direction == Account.Direction.CREDIT
        opening = (cr_open - dr_open) if is_credit else (dr_open - cr_open)
        movement = (credit - debit) if is_credit else (debit - credit)
        if not include_zero and opening == 0 and debit == 0 and credit == 0:
            continue
        results.append({
            'account_id': pk,
            'code': row.code,
            'name': row.name,
            'account_type': row.account_type,
            'account_type_display': row.get_account_type_display(),
            'direction': row.direction,
            'direction_display': row.get_direction_display(),
            'opening': _fmt(opening),
            'debit': _fmt(debit),
            'credit': _fmt(credit),
            'closing': _fmt(opening + movement),
        })
    return results


def ledger_lines(schema, *, date_from=None, date_to=None, org=None, partner=None,
                 product=None, posting_type=None, account=None, account_code=None,
                 limit=1000):
    """明细账：逐条 FactLine，带源单据信息供穿透。"""
    qs = _base_queryset(
        schema, date_from=date_from, date_to=date_to, org=org, partner=partner,
        product=product, posting_type=posting_type, account=account,
        account_code=account_code,
    ).select_related('fact', 'account', 'partner', 'product', 'org')
    qs = qs.order_by('fact__date_acct', 'fact_id', 'line_no', 'id')
    total = qs.count()
    rows = []
    for line in qs[:limit]:
        fact = line.fact
        rows.append({
            'id': line.id,
            'fact_id': fact.id,
            'date': fact.date_acct.isoformat(),
            'period_id': fact.period_id,
            'doc_type': fact.doc_type,
            'doc_id': fact.doc_id,
            'doc_no': fact.doc_no,
            'posting_type': fact.posting_type,
            'kind': fact.kind,
            'account_id': line.account_id,
            'account_code': line.account.code,
            'account_name': line.account.name,
            'description': line.description or fact.description,
            'debit': _fmt(line.amount_acct_dr),
            'credit': _fmt(line.amount_acct_cr),
            'source_debit': _fmt(line.amount_source_dr),
            'source_credit': _fmt(line.amount_source_cr),
            'currency_code': fact.currency.code,
            'partner_id': line.partner_id,
            'partner_name': line.partner.name if line.partner else '',
            'product_id': line.product_id,
            # Product 继承 content.ContentBase，显示字段是 title 而非 name；
            # 早期误写 .name，一旦分录行带产品段就抛 AttributeError → 明细账接口 500。
            'product_name': line.product.title if line.product else '',
            'org_id': line.org_id,
            'org_name': line.org.name if line.org else '',
        })
    return rows, total
