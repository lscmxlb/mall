"""应收/应付账龄分析（spec §5.9）：按到期日分桶，数据来自未结清单据。"""
from datetime import date
from decimal import Decimal

from .models import Payable, Receivable

ZERO = Decimal('0.00')

BUCKETS = [
    ('not_due', '未到期', None, 0),
    ('d1_30', '1-30 天', 1, 30),
    ('d31_60', '31-60 天', 31, 60),
    ('d61_90', '61-90 天', 61, 90),
    ('d90_plus', '90 天以上', 91, None),
]


def _money(value):
    return f'{(value or ZERO):.2f}'


def _bucket(days_overdue):
    if days_overdue <= 0:
        return 'not_due'
    for key, _label, start, end in BUCKETS:
        if start is None:
            continue
        if days_overdue >= start and (end is None or days_overdue <= end):
            return key
    return 'd90_plus'


def aging_report(direction='receivable', as_of=None, org=None):
    """账龄表：按往来单位汇总未结金额，并给出逐单明细。"""
    as_of = as_of or date.today()
    if direction == 'receivable':
        model = Receivable
        open_field = 'received_amount'
        doc_label = '应收'
    else:
        model = Payable
        open_field = 'paid_amount'
        doc_label = '应付'

    qs = model.objects.select_related('partner').exclude(status='paid')
    if org is not None and direction == 'receivable':
        qs = qs.filter(org=org)

    partners = {}
    details = []
    totals = {key: ZERO for key, *_ in BUCKETS}
    total_open = ZERO
    for doc in qs.order_by('due_date', 'id'):
        open_amount = doc.amount - getattr(doc, open_field)
        if open_amount <= 0:
            continue
        days_overdue = (as_of - doc.due_date).days if doc.due_date else 0
        key = _bucket(days_overdue)
        partner = doc.partner
        row = partners.setdefault(partner.id, {
            'partner_id': partner.id,
            'partner_name': partner.name,
            **{bucket: ZERO for bucket, *_ in BUCKETS},
            'total': ZERO,
        })
        row[key] += open_amount
        row['total'] += open_amount
        totals[key] += open_amount
        total_open += open_amount
        details.append({
            'doc_id': doc.id,
            'doc_no': doc.code,
            'partner_id': partner.id,
            'partner_name': partner.name,
            'due_date': doc.due_date.isoformat() if doc.due_date else None,
            'days_overdue': max(days_overdue, 0),
            'bucket': key,
            'amount': _money(doc.amount),
            'open_amount': _money(open_amount),
            'status': doc.status,
        })

    partner_rows = []
    for row in partners.values():
        partner_rows.append({
            **{key: _money(value) for key, value in row.items() if key in totals},
            'partner_id': row['partner_id'],
            'partner_name': row['partner_name'],
            'total': _money(row['total']),
        })

    return {
        'direction': direction,
        'direction_label': doc_label,
        'as_of': as_of.isoformat(),
        'buckets': [
            {'key': key, 'label': label, 'amount': _money(totals[key])}
            for key, label, _start, _end in BUCKETS
        ],
        'partners': sorted(partner_rows, key=lambda r: -Decimal(r['total'])),
        'details': details,
        'total': _money(total_open),
        'count': len(details),
    }
