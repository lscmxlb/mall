from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    DebtStatus,
    DepositLog,
    DepositLogType,
    DepositStatus,
    TicketAccount,
    TicketAccountStatus,
    TicketLog,
    TicketType,
)


SIGN_RULES = {
    TicketType.BUY: 1,
    TicketType.GIFT: 1,
    TicketType.COUPON_GIFT: 1,
    TicketType.AD_EXCHANGE: 1,
    TicketType.VERIFY: -1,
    TicketType.REFUND: -1,
    TicketType.ADMIN_ADJUST: 0,
}


def _validate_change(ticket_type, change):
    rule = SIGN_RULES.get(ticket_type)
    if rule is None:
        raise ValueError(f'未知水票流水类型: {ticket_type}')
    if change == 0:
        raise ValueError('水票变动桶数不能为 0')
    if rule > 0 and change < 0:
        raise ValueError('该流水类型只允许增加桶数')
    if rule < 0 and change > 0:
        raise ValueError('该流水类型只允许扣减桶数')


def get_or_create_account(user, product=None):
    account, _ = TicketAccount.objects.get_or_create(
        user=user, product=product,
        defaults={'ticket_no': f'T{user.pk:06d}{product.pk if product else 0:04d}'},
    )
    return account


def apply_ticket_change(
    user, product, change, ticket_type, *, order_id=0, remark='',
    source_type=0, source_id=None, account=None,
):
    """唯一账户写入口：事务 + 行锁 + 流水 + 幂等来源。"""
    _validate_change(ticket_type, change)
    with transaction.atomic():
        if account is None:
            account = get_or_create_account(user, product)
            account = TicketAccount.objects.select_for_update().get(pk=account.pk)
        else:
            account = TicketAccount.objects.select_for_update().get(pk=account.pk)

        if source_type:
            existing = TicketLog.objects.filter(
                source_type=source_type, source_id=source_id,
            ).first()
            if existing:
                return existing, False

        before = account.remaining_buckets
        if change > 0:
            account.total_buckets += change
        else:
            account.used_buckets += -change
        account.remaining_buckets = account.total_buckets - account.used_buckets
        if account.remaining_buckets >= 0 and account.status == TicketAccountStatus.EXPIRED:
            account.status = TicketAccountStatus.ACTIVE
        account.save(update_fields=[
            'total_buckets', 'used_buckets', 'remaining_buckets', 'status', 'updated_at',
        ])

        log = TicketLog.objects.create(
            user=user, account=account, order_id=order_id,
            change_buckets=change, before_buckets=before,
            after_buckets=account.remaining_buckets, type=ticket_type,
            remark=remark, source_type=source_type, source_id=source_id,
        )
        return log, True


def buy_ticket(user, product, buckets, *, order_id=0, amount=0, valid_days=365, source_id=None):
    if buckets <= 0:
        raise ValueError('购买桶数必须大于 0')
    if source_id:
        existing = TicketLog.objects.filter(source_type=1, source_id=source_id).first()
        if existing:
            return existing, False
    account = get_or_create_account(user, product)
    account.valid_start = account.valid_start or timezone.localdate()
    account.valid_end = account.valid_end or (
        timezone.localdate() + timezone.timedelta(days=valid_days)
    )
    account.is_new_customer = False
    account.original_order_id = order_id or account.original_order_id
    account.water_ticket_amount = (account.water_ticket_amount or Decimal('0')) + Decimal(amount)
    account.save(update_fields=[
        'valid_start', 'valid_end', 'is_new_customer', 'original_order_id',
        'water_ticket_amount', 'updated_at',
    ])
    return apply_ticket_change(
        user, product, buckets, TicketType.BUY, order_id=order_id,
        remark='购买水票', source_type=1 if source_id else 0, source_id=source_id,
        account=account,
    )


def gift_ticket(user, product, buckets, *, order_id=0, remark='买赠赠送', source_id=None):
    return apply_ticket_change(
        user, product, buckets, TicketType.GIFT, order_id=order_id,
        remark=remark, source_type=2 if source_id else 0, source_id=source_id,
    )


def verify_ticket(user, product, buckets, *, order_id=0, remark='核销扣减', source_id=None):
    if buckets <= 0:
        raise ValueError('核销桶数必须大于 0')
    return apply_ticket_change(
        user, product, -buckets, TicketType.VERIFY, order_id=order_id,
        remark=remark, source_type=3 if source_id else 0, source_id=source_id,
    )


def refund_ticket(user, product, buckets, *, order_id=0, remark='退款扣回', source_id=None):
    if buckets <= 0:
        raise ValueError('退款桶数必须大于 0')
    return apply_ticket_change(
        user, product, -buckets, TicketType.REFUND, order_id=order_id,
        remark=remark, source_type=4 if source_id else 0, source_id=source_id,
    )


def adjust_ticket(user, product, change, *, operator='admin', remark='后台调整', source_id=None):
    return apply_ticket_change(
        user, product, change, TicketType.ADMIN_ADJUST,
        remark=f'{remark} | {operator}', source_type=5 if source_id else 0, source_id=source_id,
    )


def recompute_account(account):
    """以流水重算 total/used/remaining；只用于对账修复，不覆盖流水。"""
    positive = 0
    negative = 0
    for row in account.logs.values('change_buckets'):
        value = row['change_buckets']
        if value > 0:
            positive += value
        else:
            negative += -value
    return {
        'total_buckets': positive,
        'used_buckets': negative,
        'remaining_buckets': positive - negative,
        'log_count': account.logs.count(),
    }


def account_diff(account):
    expected = recompute_account(account)
    return {
        'expected': expected,
        'actual': {
            'total_buckets': account.total_buckets,
            'used_buckets': account.used_buckets,
            'remaining_buckets': account.remaining_buckets,
        },
        'diff': {
            'total_buckets': account.total_buckets - expected['total_buckets'],
            'used_buckets': account.used_buckets - expected['used_buckets'],
            'remaining_buckets': account.remaining_buckets - expected['remaining_buckets'],
        },
    }


@transaction.atomic
def record_deposit_payment(
    user, *, count, amount, order_id=0, pay_type='', pay_order_id_text='', remark='',
):
    if count <= 0:
        raise ValueError('押金桶数必须大于 0')
    deposit = BucketDeposit.objects.create(
        user=user, order_id=order_id, deposit_count=count,
        deposit_amount=amount, paid_amount=amount,
        status=DepositStatus.PAID, pay_type=pay_type,
        pay_order_id_text=pay_order_id_text, paid_time=timezone.now(),
        remark=remark,
    )
    before = BucketDeposit.objects.filter(user=user, status=DepositStatus.PAID).exclude(
        pk=deposit.pk,
    ).aggregate(total=Sum('paid_amount'))['total'] or Decimal('0')
    DepositLog.objects.create(
        user=user, type=DepositLogType.PAY, bucket_count=count,
        amount=amount, unit_price=(amount / count) if count else Decimal('0'),
        order_sn=pay_order_id_text, pay_type=pay_type, status=1,
        before_count=0, after_count=count, operator='system', remark=remark,
    )
    return deposit, before + amount


@transaction.atomic
def refund_deposit(user, *, count, amount, order_id='', operator='system', remark='退桶退款'):
    if count <= 0:
        raise ValueError('退桶数必须大于 0')
    remaining = outstanding_deposit_count(user)['remaining']
    if count > remaining:
        raise ValueError(f'可退押金桶数不足：剩余 {remaining} 桶')
    before = remaining
    log = DepositLog.objects.create(
        user=user, type=DepositLogType.REFUND, bucket_count=-count,
        amount=-amount, unit_price=(amount / count) if count else Decimal('0'),
        order_sn=order_id, status=1, operator=operator,
        before_count=before, after_count=before - count, remark=remark,
    )
    return log


def outstanding_deposit_count(user, product=None):
    paid = BucketDeposit.objects.filter(
        user=user, status=DepositStatus.PAID,
    ).aggregate(total=Sum('deposit_count'))['total'] or 0
    refunded = DepositLog.objects.filter(
        user=user, type=DepositLogType.REFUND,
    ).aggregate(total=Sum('bucket_count'))['total'] or 0
    debt = BucketDebt.objects.filter(
        user=user, status=DebtStatus.PENDING,
    )
    if product is not None:
        debt = debt.filter(product=product)
    pending = debt.aggregate(total=Sum('debt_buckets'))['total'] or 0
    return {
        'paid': paid,
        'refunded': -refunded,
        'remaining': max(0, paid + refunded),
        'pending_debt': pending,
    }


@transaction.atomic
def record_bucket_debt(
    user, *, order_id, delivery_buckets, deposit_count, product=None,
    store=None, delivery_man_id=0, unit_price=Decimal('30.00'), remark='',
):
    if delivery_buckets < 0:
        raise ValueError('配送桶数不能为负')
    debt_buckets = max(0, delivery_buckets - deposit_count)
    if debt_buckets == 0:
        return None
    return BucketDebt.objects.create(
        user=user, order_id=order_id, delivery_man_id=delivery_man_id,
        store=store, product=product, delivery_buckets=delivery_buckets,
        deposit_count=deposit_count, debt_buckets=debt_buckets,
        unit_price=unit_price, debt_amount=unit_price * debt_buckets,
        status=DebtStatus.PENDING, remark=remark,
    )


@transaction.atomic
def pay_bucket_debt(debt, *, operator='system'):
    debt = BucketDebt.objects.select_for_update().get(pk=debt.pk)
    if debt.status == DebtStatus.PAID:
        return debt, False
    debt.status = DebtStatus.PAID
    debt.paid_time = timezone.now()
    debt.remark = f'{debt.remark} | 补缴确认 {operator}'.strip(' |')
    debt.save(update_fields=['status', 'paid_time', 'remark', 'updated_at'])
    record_deposit_payment(
        debt.user, count=debt.debt_buckets, amount=debt.debt_amount,
        order_id=debt.order_id, pay_type='supplement',
        pay_order_id_text=f'DEBT-{debt.pk}',
        remark=f'欠桶补缴 {debt.debt_buckets} 桶',
    )
    return debt, True


@transaction.atomic
def grant_credit(user, count, product=None):
    if count <= 0:
        raise ValueError('授信桶数必须大于 0')
    pool, _ = BucketCredit.objects.select_for_update().get_or_create(
        user=user, product=product,
    )
    pool.credit_total += count
    pool.save(update_fields=['credit_total', 'updated_at'])
    return pool


def resolve_credit_pool(user, product=None):
    """显式商品池优先，其次全局池；返回 (account, available)。"""
    if product is not None:
        credit = BucketCredit.objects.filter(user=user, product=product).first()
        if credit and credit.available > 0:
            return credit, credit.available
    credit = BucketCredit.objects.filter(user=user, product__isnull=True).first()
    if credit:
        return credit, credit.available
    return None, 0


@transaction.atomic
def reserve_credit(user, count, product=None):
    if count <= 0:
        raise ValueError('占用信用桶数必须大于 0')
    pool, available = resolve_credit_pool(user, product)
    if pool is None:
        return {'reserved': 0, 'shortfall': count, 'pool': None}
    pool = BucketCredit.objects.select_for_update().get(pk=pool.pk)
    reserved = min(count, pool.available)
    pool.credit_used += reserved
    pool.save(update_fields=['credit_used', 'updated_at'])
    return {'reserved': reserved, 'shortfall': count - reserved, 'pool': pool}


@transaction.atomic
def reserve_pool_credit(pool, count):
    if count <= 0:
        raise ValueError('占用信用桶数必须大于 0')
    pool = BucketCredit.objects.select_for_update().get(pk=pool.pk)
    reserved = min(count, pool.available)
    pool.credit_used += reserved
    pool.save(update_fields=['credit_used', 'updated_at'])
    return {'reserved': reserved, 'shortfall': count - reserved, 'pool': pool}


@transaction.atomic
def release_credit(pool, count):
    if count <= 0:
        raise ValueError('释放信用桶数必须大于 0')
    pool = BucketCredit.objects.select_for_update().get(pk=pool.pk)
    released = min(count, pool.credit_used)
    pool.credit_used -= released
    pool.save(update_fields=['credit_used', 'updated_at'])
    return released

def ad_points_balance(user):
    from users.models_p1 import UserIntegralLog

    return UserIntegralLog.objects.filter(user=user).aggregate(
        total=Sum('amount'),
    )['total'] or 0


@transaction.atomic
def exchange_ad_points(user, rule, *, operator='admin'):
    """扣广告积分并发放水票；来源幂等由兑换记录承担。"""
    from users.models_p1 import UserIntegralLog

    from .models import AdExchangeRecord

    if not rule.status:
        raise ValueError('兑换规则已停用')
    if rule.points_cost <= 0 or rule.buckets <= 0:
        raise ValueError('兑换规则配置不合法')
    balance = ad_points_balance(user)
    if balance < rule.points_cost:
        raise ValueError(f'积分不足：当前 {balance}，需要 {rule.points_cost}')
    if rule.daily_limit > 0:
        today = timezone.localdate()
        used = AdExchangeRecord.objects.filter(
            user=user, rule=rule, status=1, created_at__date=today,
        ).count()
        if used >= rule.daily_limit:
            raise ValueError(f'今日兑换次数已达上限（{rule.daily_limit} 次）')
    record = AdExchangeRecord.objects.create(
        user=user, rule=rule, points_cost=rule.points_cost,
        buckets=rule.buckets, status=0, operator=operator, remark='广告积分换水',
    )
    log = UserIntegralLog.objects.create(
        user=user, type='spend', source='other', amount=-rule.points_cost,
        balance=balance - rule.points_cost, reason=f'积分换水：{rule.name}',
    )
    ticket_log, _ = apply_ticket_change(
        user, rule.product, rule.buckets, TicketType.AD_EXCHANGE,
        remark=f'积分换水：{rule.name}',
    )
    record.status = 1
    record.ticket_log = ticket_log
    record.save(update_fields=['status', 'ticket_log'])
    return record, log
