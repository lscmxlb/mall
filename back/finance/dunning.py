"""催收（spec §5.11）：按逾期天数匹配级别，批量生成催收函并回写应收。"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from core.services import next_number

from .models import Dunning, DunningRun, DunningRunLine, Receivable

MONEY = Decimal('0.01')


class DunningError(Exception):
    pass


def _money(value):
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def resolve_level(days_overdue, dunning=None):
    """按逾期天数取催收级别；指定级别时校验区间。"""
    if dunning is not None:
        if days_overdue < dunning.days_from or (
            dunning.days_to is not None and days_overdue > dunning.days_to
        ):
            raise DunningError(
                f'逾期 {days_overdue} 天不在级别「{dunning.name}」的区间内'
            )
        return dunning
    candidates = Dunning.objects.filter(
        is_active=True, days_from__lte=days_overdue,
    ).order_by('-days_from')
    for level in candidates:
        if level.days_to is None or days_overdue <= level.days_to:
            return level
    return None


def _letter_text(*, as_of, line):
    return (
        f'尊敬的{line["partner_name"]}：\n\n'
        f'截至 {as_of}，贵司/贵单位尚有应收款项未结清：\n'
        f'  应收单号：{line["doc_no"]}\n'
        f'  到期日：{line["due_date"].isoformat() if line["due_date"] else "-"}\n'
        f'  逾期天数：{line["days_overdue"]} 天\n'
        f'  未结金额：¥{line["open_amount"]:.2f}\n'
        f'  催收费用：¥{line["fee"]:.2f}（费率 {line["fee_percent"]}%）\n'
        f'  逾期利息：¥{line["interest"]:.2f}（利率 {line["interest_percent"]}%）\n\n'
        f'请尽快安排付款。如有疑问，请及时与我司财务联系。\n'
    )


@transaction.atomic
def run_dunning(*, as_of=None, dunning=None, org=None, operator=None):
    """生成催收批次：选逾期未收应收，按级别计费并回写应收催收状态。"""
    as_of = as_of or date.today()
    qs = Receivable.objects.select_related('partner').exclude(
        status=Receivable.Status.PAID,
    )
    if org is not None:
        qs = qs.filter(org=org)

    rows = []
    total_amount = Decimal('0.00')
    total_fee = Decimal('0.00')
    total_interest = Decimal('0.00')
    for receivable in qs.order_by('due_date', 'id'):
        if not receivable.due_date or receivable.due_date >= as_of:
            continue
        open_amount = receivable.open_amount
        if open_amount <= 0:
            continue
        days_overdue = (as_of - receivable.due_date).days
        if dunning is not None:
            if days_overdue < dunning.days_from or (
                dunning.days_to is not None and days_overdue > dunning.days_to
            ):
                continue
            level = dunning
        else:
            level = resolve_level(days_overdue)
            if level is None:
                continue
        fee = _money(open_amount * level.fee_percent / Decimal('100'))
        interest = _money(open_amount * level.interest_percent / Decimal('100'))
        row = {
            'receivable': receivable,
            'partner_name': receivable.partner.name,
            'doc_no': receivable.code,
            'due_date': receivable.due_date,
            'days_overdue': days_overdue,
            'level': level.level,
            'open_amount': open_amount,
            'fee': fee,
            'interest': interest,
            'fee_percent': level.fee_percent,
            'interest_percent': level.interest_percent,
        }
        row['letter_text'] = _letter_text(as_of=as_of, line=row)
        rows.append(row)
        total_amount += open_amount
        total_fee += fee
        total_interest += interest

    if not rows:
        raise DunningError('没有符合条件的逾期应收')

    run = DunningRun.objects.create(
        doc_no=next_number('dunning_run'),
        run_date=timezone.localdate(),
        as_of_date=as_of,
        dunning=dunning,
        total_amount=_money(total_amount),
        total_fee=_money(total_fee),
        total_interest=_money(total_interest),
        line_count=len(rows),
        org=org,
        created_by=operator,
    )
    now = timezone.now()
    lines = []
    for row in rows:
        receivable = row.pop('receivable')
        row.pop('fee_percent', None)
        row.pop('interest_percent', None)
        lines.append(DunningRunLine(run=run, receivable=receivable, **row))
        receivable.dunning_level = row['level']
        receivable.last_dunned_at = now
        receivable.save(update_fields=['dunning_level', 'last_dunned_at', 'updated_at'])
    DunningRunLine.objects.bulk_create(lines)
    return run


def letter_document(run, line=None):
    """催收函纯文本：单条或整批（打印引擎的最小实现）。"""
    if line is not None:
        return line.letter_text
    blocks = [f'催收批次 {run.doc_no}（截止 {run.as_of_date}）\n']
    for item in run.lines.all():
        blocks.append(item.letter_text)
        blocks.append('-' * 40 + '\n')
    return '\n'.join(blocks)
