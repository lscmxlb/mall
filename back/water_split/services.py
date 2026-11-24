from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    AmountMode,
    CompanyBalance,
    DepositCustody,
    FundPool,
    PoolType,
    SplitDailyReport,
    SplitOrder,
    SplitOrderStatus,
    SplitRecord,
    SplitRecordStatus,
    SplitRefundLog,
    SplitSettleLog,
    SplitRule,
    YsepayBankImport,
    YsepayBankStatement,
    YsepayDivLog,
    YsepayDivStatus,
    YsepayTrade,
    YsepayTradeStatus,
)

Q4 = Decimal('0.0001')
Q2 = Decimal('0.01')


def _q4(value):
    return Decimal(str(value or 0)).quantize(Q4, rounding=ROUND_HALF_UP)


def _q2(value):
    return Decimal(str(value or 0)).quantize(Q2, rounding=ROUND_HALF_UP)


def ensure_fund_pools():
    defaults = [
        ('water_fee', '水费', PoolType.INCOME, 1),
        ('delivery_fee', '运费', PoolType.INCOME, 2),
        ('deposit', '押金', PoolType.CUSTODY, 3),
    ]
    pools = []
    for code, name, pool_type, sort in defaults:
        pool, _ = FundPool.objects.update_or_create(
            pool_code=code,
            defaults={
                'pool_name': name, 'pool_type': pool_type,
                'sort': sort, 'status': True,
            },
        )
        pools.append(pool)
    return pools


def resolve_rule(product=None, region=None):
    """规则匹配优先级：商品+地区 > 商品全局 > 地区默认 > 全局默认。"""
    qs = SplitRule.objects.filter(status=True)
    candidates = []
    if product is not None:
        if region is not None:
            candidates.append(qs.filter(product=product, region=region).first())
        candidates.append(qs.filter(product=product, region__isnull=True).first())
    if region is not None:
        candidates.append(qs.filter(product__isnull=True, region=region).first())
    candidates.append(qs.filter(product__isnull=True, region__isnull=True).first())
    for rule in candidates:
        if rule is not None:
            return rule
    return None


def _balance(account, lock=False):
    qs = CompanyBalance.objects
    if lock:
        qs = qs.select_for_update()
    balance, _ = qs.get_or_create(account=account)
    return balance


def _split_records(rule, pool_amounts):
    """按规则把各资金池拆到分账方，返回待创建的分账流水字典。"""
    records = []
    items = rule.items.select_related('account').order_by('sort', 'id') if rule else []
    for item in items:
        pool_amount = _q4(pool_amounts.get(item.fund_pool_code, 0))
        if item.amount_mode == AmountMode.PERCENT:
            gross = _q4(pool_amount * item.amount_value / Decimal('100'))
        else:
            gross = _q4(item.amount_value)
        if item.is_custody:
            fee_rate = Decimal('0')
        else:
            fee_rate = item.withdraw_fee_rate
            if fee_rate is None:
                fee_rate = item.account.withdraw_fee_rate or Decimal('0')
        fee = _q4(gross * fee_rate) if gross > 0 else Decimal('0')
        net = _q4(gross - fee)
        records.append({
            'account': item.account,
            'account_type': item.account.account_type,
            'fund_pool_code': item.fund_pool_code,
            'gross_amount': gross,
            'fee_rate': fee_rate,
            'fee_amount': fee,
            'net_amount': net,
            'is_custody': item.is_custody,
            'is_subsidy': item.is_subsidy,
            'settle_status': SplitRecordStatus.PENDING,
        })
    return records


@transaction.atomic
def create_split_order(
    *, order=None, legacy_order_id=0, total_amount=0, pool_amounts=None,
    rule=None, region=None, order_sn='', remark='',
):
    if order is not None:
        existing = SplitOrder.objects.select_for_update().filter(order=order).first()
        if existing:
            return existing, False
    if legacy_order_id:
        existing = SplitOrder.objects.select_for_update().filter(legacy_order_id=legacy_order_id).first()
        if existing:
            return existing, False

    pool_amounts = {k: _q4(v) for k, v in (pool_amounts or {}).items()}
    region_key = region.pk if region is not None else 0
    if rule is None:
        rule = resolve_rule(
            product=order.items.first().product if order is not None and order.items.exists() else None,
            region=region,
        )
    split_order = SplitOrder.objects.create(
        order=order, legacy_order_id=legacy_order_id, region=region, region_key=region_key,
        rule=rule, total_amount=_q2(total_amount),
        pool_amounts={k: str(v) for k, v in pool_amounts.items()},
    )
    records_data = _split_records(rule, pool_amounts)
    records = []
    for data in records_data:
        record = SplitRecord.objects.create(
            split_order=split_order, remark=remark, **data,
        )
        records.append(record)
    split_order.split_detail = {
        'order_sn': order_sn,
        'records': [
            {
                'record_id': record.pk,
                'account_id': record.account_id,
                'account_name': record.account.account_name,
                'account_type': record.account_type,
                'fund_pool_code': record.fund_pool_code,
                'gross_amount': str(record.gross_amount),
                'fee_rate': str(record.fee_rate),
                'fee_amount': str(record.fee_amount),
                'net_amount': str(record.net_amount),
                'is_custody': record.is_custody,
                'is_subsidy': record.is_subsidy,
            }
            for record in records
        ],
    }
    split_order.save(update_fields=['split_detail', 'updated_at'])

    for record in records:
        if record.is_custody:
            continue
        balance = _balance(record.account, lock=True)
        balance.total_income = _q2(balance.total_income + record.gross_amount)
        balance.total_fee = _q2(balance.total_fee + record.fee_amount)
        balance.balance = _q2(balance.balance + record.net_amount)
        if record.is_subsidy and record.gross_amount < 0:
            balance.total_subsidy = _q2(balance.total_subsidy + (-record.gross_amount))
        balance.save()
    return split_order, True


@transaction.atomic
def settle_split_order(split_order, *, operator='system', bank_serial=''):
    split_order = SplitOrder.objects.select_for_update().get(pk=split_order.pk)
    if split_order.status == SplitOrderStatus.SETTLED:
        return [], False
    if split_order.status == SplitOrderStatus.REFUNDED:
        raise ValueError('已退款分账单不能结算')
    pending = split_order.records.filter(
        settle_status=SplitRecordStatus.PENDING, is_custody=False,
    ).select_related('account')
    grouped = defaultdict(lambda: {'gross': Decimal('0'), 'fee': Decimal('0'), 'net': Decimal('0'), 'ids': [], 'account': None})
    for record in pending:
        item = grouped[record.account_id]
        item['account'] = record.account
        item['gross'] += record.gross_amount
        item['fee'] += record.fee_amount
        item['net'] += record.net_amount
        item['ids'].append(record.pk)
    logs = []
    now = timezone.now()
    for account_id, item in grouped.items():
        logs.append(SplitSettleLog.objects.create(
            account=item['account'], record_ids=item['ids'],
            gross_amount=_q2(item['gross']), fee_amount=_q2(item['fee']),
            net_amount=_q2(item['net']), bank_name=item['account'].bank_name,
            bank_account=item['account'].bank_account, bank_serial=bank_serial,
            status=SplitSettleLog.Status.PENDING, operator=operator,
        ))
        balance = _balance(item['account'], lock=True)
        balance.total_settled = _q2(balance.total_settled + item['net'])
        balance.balance = _q2(balance.balance - item['net'])
        balance.save()
    pending.update(settle_status=SplitRecordStatus.SETTLED, settle_time=now)
    split_order.status = SplitOrderStatus.SETTLED
    split_order.settle_time = now
    split_order.save(update_fields=['status', 'settle_time', 'updated_at'])
    return logs, True


@transaction.atomic
def refund_split_order(split_order, *, refund_price, refund_id=0, order_pay_price=None):
    split_order = SplitOrder.objects.select_for_update().get(pk=split_order.pk)
    if refund_id:
        existing = SplitRefundLog.objects.filter(refund_id=refund_id).first()
        if existing:
            return existing, False
    pay_price = Decimal(str(order_pay_price if order_pay_price is not None else split_order.total_amount))
    if pay_price <= 0:
        raise ValueError('订单实付金额必须大于 0')
    refund_price = _q2(refund_price)
    ratio_delta = (refund_price / pay_price).quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)
    prior = split_order.refund_logs.aggregate(total=Sum('ratio_delta'))['total'] or Decimal('0')
    cum_ratio = min(Decimal('1'), prior + ratio_delta)
    actual_delta = cum_ratio - prior
    is_full = cum_ratio >= Decimal('1')

    clawed = []
    for record in split_order.records.select_related('account').filter(is_custody=False):
        claw_gross = _q4(record.gross_amount * actual_delta)
        claw_fee = _q4(record.fee_amount * actual_delta)
        claw_net = _q4(record.net_amount * actual_delta)
        clawed.append({
            'record_id': record.pk,
            'account_id': record.account_id,
            'fund_pool_code': record.fund_pool_code,
            'gross': str(claw_gross),
            'fee': str(claw_fee),
            'net': str(claw_net),
            'settled': record.settle_status == SplitRecordStatus.SETTLED,
        })
        balance = _balance(record.account, lock=True)
        balance.total_income = _q2(balance.total_income - claw_gross)
        balance.total_fee = _q2(balance.total_fee - claw_fee)
        if record.settle_status == SplitRecordStatus.SETTLED:
            balance.total_settled = _q2(balance.total_settled - claw_net)
        else:
            balance.balance = _q2(balance.balance - claw_net)
        balance.save()

    log = SplitRefundLog.objects.create(
        split_order=split_order, order=split_order.order,
        legacy_order_id=split_order.legacy_order_id, refund_id=refund_id,
        refund_price=refund_price, order_pay_price=_q2(pay_price),
        ratio_delta=ratio_delta, cum_ratio=cum_ratio, clawed_detail={'records': clawed},
        is_full=is_full,
    )
    if is_full:
        split_order.status = SplitOrderStatus.REFUNDED
        split_order.save(update_fields=['status', 'updated_at'])
    return log, True


@transaction.atomic
def record_deposit_custody(
    *, account, user, order=None, legacy_order_id=0, deposit_count=0,
    deposit_amount=0, rent_amount=0, rent_fee=0,
):
    if order is not None:
        existing = DepositCustody.objects.select_for_update().filter(
            account=account, user=user, order=order, status=DepositCustody.Status.CUSTODY,
        ).first()
        if existing:
            return existing, False
    custody = DepositCustody.objects.create(
        account=account, user=user, order=order, legacy_order_id=legacy_order_id,
        deposit_count=deposit_count, deposit_amount=_q2(deposit_amount),
        rent_amount=_q4(rent_amount), rent_fee=_q4(rent_fee),
    )
    return custody, True


@transaction.atomic
def refund_deposit_custody(custody, *, amount):
    custody = DepositCustody.objects.select_for_update().get(pk=custody.pk)
    if custody.status == DepositCustody.Status.RETURNED:
        return custody, False
    amount = _q2(amount)
    remaining = _q2(custody.deposit_amount - custody.returned_amount)
    amount = min(amount, remaining)
    if amount <= 0:
        raise ValueError('可退还押金为 0')
    custody.returned_amount = _q2(custody.returned_amount + amount)
    if custody.returned_amount >= custody.deposit_amount:
        custody.status = DepositCustody.Status.RETURNED
    custody.save(update_fields=['returned_amount', 'status', 'updated_at'])
    return custody, True


@transaction.atomic
def register_ysepay_trade(
    *, out_order_id, order=None, order_id_text='', amount=0, payee_merc_id='',
    appid='', openid='', attach='', msg_code='', shop_date='',
):
    trade, created = YsepayTrade.objects.update_or_create(
        out_order_id=out_order_id,
        defaults={
            'order': order, 'order_id_text': order_id_text or (order.order_number if order else ''),
            'amount': amount, 'payee_merc_id': payee_merc_id, 'appid': appid,
            'openid': openid, 'attach': attach, 'msg_code': msg_code,
            'shop_date': shop_date, 'status': YsepayTradeStatus.PENDING,
        },
    )
    return trade, created


@transaction.atomic
def mark_ysepay_trade_paid(trade, *, trade_sn='', channel_recv_sn='', notify_time=0):
    trade = YsepayTrade.objects.select_for_update().get(pk=trade.pk)
    if trade.status == YsepayTradeStatus.PAID:
        return trade, False
    trade.status = YsepayTradeStatus.PAID
    trade.trade_sn = trade_sn or trade.trade_sn
    trade.channel_recv_sn = channel_recv_sn or trade.channel_recv_sn
    trade.notify_time = notify_time or trade.notify_time
    trade.save(update_fields=['status', 'trade_sn', 'channel_recv_sn', 'notify_time', 'updated_at'])
    return trade, True


def build_div_list(split_order):
    items = []
    for record in split_order.records.select_related('account').filter(is_custody=False):
        items.append({
            'account_id': record.account_id,
            'account_name': record.account.account_name,
            'merc_id': record.account.ysepay_merc_id,
            'fund_pool_code': record.fund_pool_code,
            'amount': int((record.net_amount * 100).to_integral_value()),
        })
    return items


@transaction.atomic
def register_div_log(split_order, *, out_order_id='', payee_merc_id='', shop_date=''):
    existing = YsepayDivLog.objects.select_for_update().filter(out_order_id=out_order_id).first() if out_order_id else None
    if existing:
        return existing, False
    div_list = build_div_list(split_order)
    total = sum(item['amount'] for item in div_list)
    div = YsepayDivLog.objects.create(
        order=split_order.order, order_id_text=split_order.order.order_number if split_order.order else '',
        out_order_id=out_order_id, shop_date=shop_date, payee_merc_id=payee_merc_id,
        amount=int((split_order.total_amount * 100).to_integral_value()),
        div_list=div_list, div_total=total,
        status=YsepayDivStatus.PENDING if div_list else YsepayDivStatus.SKIPPED,
        skip_reason='无分账明细' if not div_list else '',
    )
    return div, True


@transaction.atomic
def mark_div_result(div_log, *, status, sub_code='', sub_msg='', notify_raw=None, notify_time=0):
    div_log = YsepayDivLog.objects.select_for_update().get(pk=div_log.pk)
    div_log.status = status
    div_log.sub_code = sub_code or div_log.sub_code
    div_log.sub_msg = sub_msg or div_log.sub_msg
    if notify_raw is not None:
        div_log.notify_raw = notify_raw
    if notify_time:
        div_log.notify_time = notify_time
    div_log.save(update_fields=['status', 'sub_code', 'sub_msg', 'notify_raw', 'notify_time', 'updated_at'])
    return div_log


@transaction.atomic
def import_bank_statements(*, merc_id, account_name='', period='', file_name='', rows=None, admin_id=0):
    rows = rows or []
    batch = YsepayBankImport.objects.create(
        merc_id=merc_id, account_name=account_name, period=period,
        file_name=file_name, row_total=len(rows), admin_id=admin_id,
    )
    statements = []
    income_count = expense_count = 0
    income_amount = expense_amount = fee_amount = 0
    for row in rows:
        direction = int(row.get('direction', 1))
        amount = int(row.get('amount', 0))
        fee = int(row.get('fee', 0))
        net_amount = int(row.get('net_amount', amount - fee))
        statement = YsepayBankStatement.objects.create(
            import_batch=batch, merc_id=merc_id, trade_date=row.get('trade_date', ''),
            direction=direction, amount=amount, fee=fee, net_amount=net_amount,
            balance=int(row.get('balance', 0)), counterparty=row.get('counterparty', ''),
            summary=row.get('summary', ''), serial_no=row.get('serial_no', ''),
            raw_json=row,
        )
        statements.append(statement)
        fee_amount += fee
        if direction == 1:
            income_count += 1
            income_amount += amount
        else:
            expense_count += 1
            expense_amount += amount
    batch.income_count = income_count
    batch.income_amount = income_amount
    batch.fee_amount = fee_amount
    batch.expense_count = expense_count
    batch.expense_amount = expense_amount
    batch.save(update_fields=['income_count', 'income_amount', 'fee_amount', 'expense_count', 'expense_amount', 'updated_at'])
    return batch, statements


def _report_for(day, region_key):
    orders = SplitOrder.objects.filter(created_at__date=day)
    if region_key:
        orders = orders.filter(region_key=region_key)
    order_count = orders.count()
    split_amount = orders.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    refunds = SplitRefundLog.objects.filter(created_at__date=day)
    if region_key:
        refunds = refunds.filter(split_order__region_key=region_key)
    refund_count = refunds.count()
    refund_amount = refunds.aggregate(total=Sum('refund_price'))['total'] or Decimal('0')
    custody = DepositCustody.objects.filter(created_at__date=day)
    if region_key:
        custody = custody.filter(order__split_order__region_key=region_key)
    deposit_in = custody.aggregate(total=Sum('deposit_amount'))['total'] or Decimal('0')
    divs = YsepayDivLog.objects.filter(created_at__date=day)
    if region_key:
        divs = divs.filter(order__split_order__region_key=region_key)
    pending_count = divs.filter(status=YsepayDivStatus.PENDING).count()
    failed = divs.filter(status=YsepayDivStatus.FAILED)
    diff_count = failed.count()
    diff_amount = Decimal('0')
    for div in failed:
        diff_amount += Decimal(div.amount) / 100
    payload = {}
    records = SplitRecord.objects.filter(split_order__in=orders).values(
        'account__account_name', 'fund_pool_code',
    ).annotate(total=Sum('net_amount'))
    for row in records:
        account = row['account__account_name']
        payload.setdefault(account, {})[row['fund_pool_code']] = str(row['total'])
    return {
        'report_date': day, 'region_key': region_key, 'order_count': order_count,
        'split_amount': _q2(split_amount), 'refund_count': refund_count,
        'refund_amount': _q2(refund_amount), 'deposit_in': _q2(deposit_in),
        'ysepay_pending_count': pending_count, 'ysepay_diff_count': diff_count,
        'ysepay_diff_amount': _q2(diff_amount), 'payload': payload,
    }


@transaction.atomic
def build_daily_report(day=None, region=None):
    day = day or timezone.localdate()
    region_key = region.pk if region is not None else 0
    regions = [0]
    if region is None:
        regions += list(SplitOrder.objects.filter(created_at__date=day).values_list('region_key', flat=True).distinct())
    reports = []
    for key in regions:
        data = _report_for(day, key)
        report, _ = SplitDailyReport.objects.update_or_create(
            report_date=day, region_key=key,
            defaults={
                'region': region if key else None, 'status': SplitDailyReport.Status.DONE,
                **data,
            },
        )
        reports.append(report)
    return reports

@transaction.atomic
def mark_trade_delivered(trade, *, delivered_at=None, fail_msg=''):
    """记录担保交易发货结果：deliver_status 0未发 1已发 2失败。"""
    trade = YsepayTrade.objects.select_for_update().get(pk=trade.pk)
    if trade.status != YsepayTradeStatus.PAID:
        raise ValueError('仅已支付交易可发货')
    ts = int(delivered_at or timezone.now().timestamp())
    if fail_msg:
        trade.deliver_status = 2
        trade.deliver_fail_msg = fail_msg[:255]
    else:
        trade.deliver_status = 1
        trade.deliver_time = ts
        trade.deliver_fail_msg = ''
    trade.save(update_fields=['deliver_status', 'deliver_time', 'deliver_fail_msg', 'updated_at'])
    return trade


@transaction.atomic
def mark_trade_confirmed(trade, *, source=1, confirmed_at=None):
    """人工/查询兜底确认收货；程序不自动确认。"""
    trade = YsepayTrade.objects.select_for_update().get(pk=trade.pk)
    if trade.status != YsepayTradeStatus.PAID:
        raise ValueError('仅已支付交易可确认收货')
    ts = int(confirmed_at or timezone.now().timestamp())
    trade.confirm_time = ts
    trade.confirm_source = source
    trade.save(update_fields=['confirm_time', 'confirm_source', 'updated_at'])
    return trade
