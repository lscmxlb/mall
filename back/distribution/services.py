from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from .models import (
    ApplyStatus,
    BrokerageDebt,
    BrokerageFrozen,
    BrokerageLog,
    BrokerageLogStatus,
    BrokerageLogType,
    BrokerageMode,
    BrokerageRule,
    GroupLeaderApply,
    LeaderApply,
    SalesmanAccount,
    SalesmanCustomer,
    SalesmanRecordType,
    SpreadApply,
    SpreadRelation,
)

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


@transaction.atomic
def bind_spread(user, spreader, *, source=''):
    if user.pk == spreader.pk:
        raise ValueError('不能绑定自己为推广人')
    existing = SpreadRelation.objects.select_for_update().filter(user=user).first()
    if existing:
        if existing.spreader_id == spreader.pk:
            return existing, False
        raise ValueError('已绑定其他推广人，需管理员先解绑')
    cursor = spreader
    seen = set()
    while cursor is not None and cursor.pk not in seen:
        if cursor.pk == user.pk:
            raise ValueError('推广关系不能形成环')
        seen.add(cursor.pk)
        relation = SpreadRelation.objects.filter(user=cursor).select_related('spreader').first()
        cursor = relation.spreader if relation else None
    relation = SpreadRelation.objects.create(user=user, spreader=spreader, source=source)
    return relation, True


def spread_chain(user, depth=3):
    chain = []
    cursor = user
    while len(chain) < depth:
        relation = SpreadRelation.objects.filter(user=cursor).select_related('spreader').first()
        if not relation:
            break
        chain.append(relation.spreader)
        cursor = relation.spreader
    return chain


def resolve_brokerage_rule(division_uid, *, product=None, member_uid=None, level_id=None):
    qs = BrokerageRule.objects.filter(status=1, division_uid=division_uid)
    if product is not None:
        qs = qs.filter(Q(base_product=product) | Q(base_product__isnull=True))
    else:
        qs = qs.filter(base_product__isnull=True)
    candidates = list(qs)
    ranked = []
    for rule in candidates:
        is_product = product is not None and rule.base_product_id == product.pk
        if rule.target_type == 2 and member_uid and rule.target_id == member_uid:
            rank = 0 if is_product else 1
        elif rule.target_type == 1 and level_id and rule.target_id == level_id:
            rank = 2 if is_product else 3
        elif rule.target_type == 1 and rule.target_id == 0:
            rank = 4 if is_product else 5
        else:
            continue
        ranked.append((rank, -rule.pk, rule))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (item[0], item[1]))
    return ranked[0][2]


def calculate_commission(rule, *, buckets=0, base_amount=0, is_new=True):
    buckets = Decimal(str(buckets or 0))
    base_amount = Decimal(str(base_amount or 0))
    if rule.brokerage_mode == BrokerageMode.UNIFORM:
        value = rule.brokerage_per_bucket * buckets
    elif rule.brokerage_mode == BrokerageMode.NEW_REPEAT:
        value = (rule.brokerage_new if is_new else rule.brokerage_repeat) * buckets
    elif rule.brokerage_mode == BrokerageMode.PERCENT:
        value = base_amount * rule.brokerage_percent / Decimal('100')
    else:
        value = Decimal('0')
    return _money(max(value, Decimal('0')))


def available_balance(user, *, now=None):
    now = now or timezone.now()
    total = BrokerageLog.objects.filter(
        user=user, status=BrokerageLogStatus.VALID,
    ).filter(Q(frozen_time__isnull=True) | Q(frozen_time__lte=now)).aggregate(
        total=Sum('number'),
    )['total']
    return _money(total)


def frozen_balance(user, *, now=None):
    now = now or timezone.now()
    total = BrokerageLog.objects.filter(
        user=user, status=BrokerageLogStatus.VALID, frozen_time__gt=now,
    ).aggregate(total=Sum('number'))['total']
    return _money(total)


def total_balance(user):
    total = BrokerageLog.objects.filter(
        user=user, status=BrokerageLogStatus.VALID,
    ).aggregate(total=Sum('number'))['total']
    return _money(total)


def _existing_log(user, source_type, source_id, log_type):
    if not source_type:
        return None
    return BrokerageLog.objects.filter(
        user=user, source_type=source_type, source_id=source_id, log_type=log_type,
    ).first()


@transaction.atomic
def accrue_commission(
    user, amount, *, source_type='', source_id=0, log_type=BrokerageLogType.WATER_ORDER,
    title='', link_id='', mark='', order_sn='', frozen_until=None, take=False,
):
    existing = _existing_log(user, source_type, source_id, log_type)
    if existing:
        return existing, False
    amount = _money(amount)
    if amount <= 0:
        return None, False
    now = timezone.now()
    balance = available_balance(user, now=now)
    if not frozen_until:
        balance += amount
    log = BrokerageLog.objects.create(
        user=user,
        link_id=link_id,
        log_type=log_type,
        title=title,
        number=amount,
        balance=balance,
        pm=1,
        mark=mark,
        status=BrokerageLogStatus.VALID,
        take=take,
        frozen_time=frozen_until,
        source_type=source_type,
        source_id=source_id,
        order_sn=order_sn,
    )
    if frozen_until:
        BrokerageFrozen.objects.create(
            user=user,
            log=log,
            price=amount,
            frozen_time=frozen_until,
            status=0,
            order_sn=order_sn,
        )
    return log, True


def release_frozen(*, now=None):
    now = now or timezone.now()
    due = BrokerageFrozen.objects.filter(status=0, frozen_time__lte=now)
    log_ids = list(due.values_list('log_id', flat=True))
    released = due.update(status=1)
    if log_ids:
        BrokerageLog.objects.filter(pk__in=log_ids).update(frozen_time=None, updated_at=now)
    return released


@transaction.atomic
def clawback_commission(user, amount, *, order_sn='', refund_ref='', refund_id=0):
    amount = _money(amount)
    if amount <= 0:
        raise ValueError('扣回金额必须大于 0')
    source_type = f'order_refund:{refund_ref}' if refund_ref else 'order_refund'
    existing = _existing_log(user, source_type, refund_id, BrokerageLogType.REFUND)
    if existing:
        return existing, BrokerageDebt.objects.filter(
            user=user, order_sn=order_sn, refund_ref=refund_ref,
        ).first()
    now = timezone.now()
    available = available_balance(user, now=now)
    deducted = min(available, amount)
    log = None
    if deducted > 0:
        log = BrokerageLog.objects.create(
            user=user,
            link_id=str(refund_id or ''),
            log_type=BrokerageLogType.REFUND,
            title='退款佣金扣回',
            number=-deducted,
            balance=available - deducted,
            pm=0,
            mark=refund_ref,
            status=BrokerageLogStatus.VALID,
            source_type=source_type,
            source_id=refund_id,
            order_sn=order_sn,
        )
    shortfall = _money(amount - deducted)
    debt = None
    if shortfall > 0:
        debt, created = BrokerageDebt.objects.get_or_create(
            user=user,
            order_sn=order_sn,
            refund_ref=refund_ref,
            defaults={
                'debt_amount': shortfall,
                'remark': '退款时佣金不足，形成欠款',
            },
        )
        if not created:
            debt.debt_amount = _money(debt.debt_amount + shortfall)
            debt.status = 0
            debt.save(update_fields=['debt_amount', 'status', 'updated_at'])
    return log, debt


@transaction.atomic
def repay_brokerage_debt(debt, amount, *, remark=''):
    debt = BrokerageDebt.objects.select_for_update().get(pk=debt.pk)
    amount = _money(amount)
    if amount <= 0:
        raise ValueError('还款金额必须大于 0')
    debt.repaid_amount = _money(debt.repaid_amount + amount)
    if debt.repaid_amount >= debt.debt_amount:
        debt.status = 1
        debt.repaid_amount = debt.debt_amount
    if remark:
        debt.remark = remark
    debt.save()
    return debt


def apply_order_commission(
    user, product, *, buckets=0, base_amount=0, division_uid=0, is_new=True,
    order_sn='', order_id=0, level_id=None, frozen_days=0,
):
    rule = resolve_brokerage_rule(
        division_uid, product=product, member_uid=user.pk, level_id=level_id,
    )
    if not rule:
        return None, False
    amount = calculate_commission(
        rule, buckets=buckets, base_amount=base_amount, is_new=is_new,
    )
    if amount <= 0:
        return None, False
    frozen_until = None
    if frozen_days:
        from datetime import timedelta
        frozen_until = timezone.now() + timedelta(days=frozen_days)
    return accrue_commission(
        user,
        amount,
        source_type='order',
        source_id=order_id,
        log_type=BrokerageLogType.WATER_ORDER,
        title=f'水订单佣金 {order_sn}'.strip(),
        link_id=str(order_id or ''),
        order_sn=order_sn,
        frozen_until=frozen_until,
    )


@transaction.atomic
def record_salesman_gift(
    salesman, *, order_sn='', order_id=0, customer=None, customer_name='',
    bucket_num=0, debt_bucket=None, promo_fee=0, division_uid=0, remark='',
):
    debt_bucket = bucket_num if debt_bucket is None else debt_bucket
    record, created = SalesmanAccount.objects.get_or_create(
        record_type=SalesmanRecordType.GIFT,
        source_type='gift_order',
        source_id=order_id,
        defaults={
            'salesman': salesman,
            'division_uid': division_uid,
            'order_sn': order_sn,
            'customer': customer,
            'customer_name': customer_name,
            'bucket_num': bucket_num,
            'debt_bucket': debt_bucket,
            'promo_fee': _money(promo_fee),
            'remark': remark,
        },
    )
    return record, created


@transaction.atomic
def record_salesman_recovery(
    salesman, *, refund_ref='', refund_id=0, order_sn='', customer=None,
    customer_name='', debt_bucket=0, promo_fee=0, division_uid=0, remark='',
):
    if debt_bucket > 0:
        debt_bucket = -debt_bucket
    record, created = SalesmanAccount.objects.get_or_create(
        record_type=SalesmanRecordType.RECOVERY,
        source_type='bucket_refund',
        source_id=refund_id,
        defaults={
            'salesman': salesman,
            'division_uid': division_uid,
            'order_sn': order_sn,
            'refund_ref': refund_ref,
            'customer': customer,
            'customer_name': customer_name,
            'debt_bucket': debt_bucket,
            'promo_fee': _money(promo_fee),
            'remark': remark,
        },
    )
    return record, created


@transaction.atomic
def record_customer_visit(customer_row, *, follow_status=None, bind_status=None, visited_at=None):
    customer_row = SalesmanCustomer.objects.select_for_update().get(pk=customer_row.pk)
    now = visited_at or timezone.now()
    if customer_row.first_visit_time is None:
        customer_row.first_visit_time = now
    customer_row.last_visit_time = now
    customer_row.visit_count += 1
    if follow_status is not None:
        customer_row.follow_status = follow_status
    if bind_status is not None:
        customer_row.bind_status = bind_status
    customer_row.save()
    return customer_row


@transaction.atomic
def record_customer_revisit(customer_row, *, next_revisit_time=None, visited_at=None):
    customer_row = SalesmanCustomer.objects.select_for_update().get(pk=customer_row.pk)
    now = visited_at or timezone.now()
    customer_row.last_revisit_time = now
    customer_row.revisit_count += 1
    if next_revisit_time is not None:
        customer_row.next_revisit_time = next_revisit_time
    customer_row.save()
    return customer_row


@transaction.atomic
def submit_spread_apply(applicant, *, nickname='', real_name='', phone='', content='', apply_leader=False, leader_supervisor=None, leader_area=''):
    return SpreadApply.objects.create(
        applicant=applicant,
        nickname=nickname,
        real_name=real_name,
        phone=phone,
        content=content,
        apply_leader=apply_leader,
        leader_supervisor=leader_supervisor,
        leader_area=leader_area,
    )


@transaction.atomic
def audit_spread_apply(apply, *, approve, auditor, reason=''):
    apply = SpreadApply.objects.select_for_update().get(pk=apply.pk)
    if apply.status != ApplyStatus.PENDING:
        raise ValueError('该申请已审核')
    apply.status = ApplyStatus.APPROVED if approve else ApplyStatus.REJECTED
    apply.audit_by = auditor
    apply.audit_time = timezone.now()
    apply.refusal_reason = '' if approve else reason
    apply.save()
    leader_apply = None
    if approve and apply.apply_leader:
        leader_apply, _ = LeaderApply.objects.get_or_create(
            spread_apply=apply,
            defaults={
                'applicant': apply.applicant,
                'name': apply.real_name,
                'phone': apply.phone,
                'area': apply.leader_area,
                'remark': apply.content,
                'supervisor': apply.leader_supervisor,
                'source': 1,
            },
        )
    return apply, leader_apply


@transaction.atomic
def submit_leader_apply(applicant, *, name='', phone='', area='', remark='', supervisor=None, source=0, spread_apply=None):
    return LeaderApply.objects.create(
        applicant=applicant,
        name=name,
        phone=phone,
        area=area,
        remark=remark,
        supervisor=supervisor,
        source=source,
        spread_apply=spread_apply,
    )


@transaction.atomic
def audit_leader_apply(apply, *, approve, auditor, remark='', store=None):
    apply = LeaderApply.objects.select_for_update().get(pk=apply.pk)
    if apply.status != ApplyStatus.PENDING:
        raise ValueError('该申请已审核')
    apply.status = ApplyStatus.APPROVED if approve else ApplyStatus.REJECTED
    apply.audit_by = auditor
    apply.audit_time = timezone.now()
    apply.audit_remark = remark
    if approve and store is not None:
        apply.store = store
    apply.save()
    return apply


@transaction.atomic
def submit_group_leader_apply(applicant, *, apply_type=1, store=None, payload=None):
    if apply_type == 2 and store is None:
        raise ValueError('关闭网点申请必须指定网点')
    return GroupLeaderApply.objects.create(
        applicant=applicant,
        apply_type=apply_type,
        store=store,
        payload=payload or {},
    )


@transaction.atomic
def audit_group_leader_apply(apply, *, approve, auditor, remark=''):
    apply = GroupLeaderApply.objects.select_for_update().get(pk=apply.pk)
    if apply.status != ApplyStatus.PENDING:
        raise ValueError('该申请已审核')
    apply.status = ApplyStatus.APPROVED if approve else ApplyStatus.REJECTED
    apply.audit_by = auditor
    apply.audit_time = timezone.now()
    apply.audit_remark = remark
    apply.save()
    return apply

# --- 团队业绩 / 提现 ---

def team_members(user, *, depth=3):
    """按推广关系向下穿透，返回 [(member, level)]，去重防环。"""
    visited = {user.pk}
    queue = [(user, 0)]
    result = []
    while queue:
        current, level = queue.pop(0)
        if level >= depth:
            continue
        relations = (
            SpreadRelation.objects.filter(spreader=current)
            .select_related('user')
            .order_by('bound_at', 'id')
        )
        for relation in relations:
            if relation.user_id in visited:
                continue
            visited.add(relation.user_id)
            result.append((relation.user, level + 1))
            queue.append((relation.user, level + 1))
    return result


def team_performance(user, *, month=None, depth=3):
    """团队业绩：直属/全团队人数、有效佣金、本月佣金、下单人数。"""
    now = month or timezone.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    members = team_members(user, depth=depth)
    member_ids = [member.pk for member, _ in members]
    level_map = {member.pk: level for member, level in members}

    logs = BrokerageLog.objects.filter(
        user_id__in=member_ids, status=BrokerageLogStatus.VALID,
    )
    totals = {
        row['user_id']: row['total'] or Decimal('0')
        for row in logs.values('user_id').annotate(total=Sum('number'))
    }
    month_totals = {
        row['user_id']: row['total'] or Decimal('0')
        for row in logs.filter(created_at__gte=month_start)
        .values('user_id').annotate(total=Sum('number'))
    }
    order_users = set(
        logs.filter(order_sn__gt='').values_list('user_id', flat=True).distinct()
    )

    rows = []
    for member, level in members:
        rows.append({
            'user_id': member.pk,
            'username': member.username,
            'name': member.get_full_name() or member.username,
            'level': level,
            'commission_total': _money(totals.get(member.pk, 0)),
            'commission_month': _money(month_totals.get(member.pk, 0)),
            'has_order': member.pk in order_users,
        })
    rows.sort(key=lambda item: (item['level'], -item['commission_total'], item['user_id']))
    return {
        'direct_count': sum(1 for _, level in members if level == 1),
        'team_count': len(members),
        'commission_total': _money(sum(totals.values(), start=Decimal('0'))),
        'commission_month': _money(sum(month_totals.values(), start=Decimal('0'))),
        'order_member_count': len(order_users),
        'members': rows,
    }


@transaction.atomic
def apply_withdrawal(user, amount, *, method='bank', fee_rate=0, real_name='',
                     bank_name='', bank_account='', alipay_account='', remark=''):
    from .models import Withdrawal, WithdrawalStatus  # noqa: F401

    try:
        amount = _money(amount)
        fee_rate = Decimal(str(fee_rate or 0))
    except Exception as exc:  # noqa: BLE001
        raise ValueError('提现金额不合法') from exc
    if amount <= 0:
        raise ValueError('提现金额必须大于 0')
    if method not in dict(Withdrawal.METHOD_CHOICES):
        raise ValueError('不支持的提现方式')
    if method == 'bank' and not bank_account:
        raise ValueError('请填写银行卡号')
    if method == 'alipay' and not alipay_account:
        raise ValueError('请填写支付宝账号')

    available = available_balance(user)
    if amount > available:
        raise ValueError(f'可提现佣金不足：当前 {available}')

    fee = _money(amount * fee_rate)
    net = _money(amount - fee)
    withdrawal = Withdrawal.objects.create(
        user=user, amount=amount, fee=fee, net_amount=net, method=method,
        real_name=real_name, bank_name=bank_name, bank_account=bank_account,
        alipay_account=alipay_account, remark=remark,
    )
    BrokerageLog.objects.create(
        user=user, log_type=BrokerageLogType.MANUAL, title='提现申请',
        number=-amount, balance=available - amount, pm=-1,
        mark=remark or '提现申请', source_type='withdrawal', source_id=withdrawal.pk,
        status=BrokerageLogStatus.VALID,
    )
    return withdrawal


@transaction.atomic
def audit_withdrawal(withdrawal, *, approved, audit_by=None, remark=''):
    from .models import Withdrawal, WithdrawalStatus

    row = Withdrawal.objects.select_for_update().get(pk=withdrawal.pk)
    if row.status != WithdrawalStatus.PENDING:
        raise ValueError('该提现申请已审核')
    row.status = WithdrawalStatus.APPROVED if approved else WithdrawalStatus.REJECTED
    row.audit_by = audit_by
    row.audit_at = timezone.now()
    row.audit_remark = remark
    row.save(update_fields=['status', 'audit_by', 'audit_at', 'audit_remark', 'updated_at'])
    if not approved:
        balance = available_balance(row.user)
        BrokerageLog.objects.create(
            user=row.user, log_type=BrokerageLogType.MANUAL, title='提现拒绝退回',
            number=row.amount, balance=balance + row.amount, pm=1,
            mark=remark or '提现拒绝退回', source_type='withdrawal_refund',
            source_id=row.pk, status=BrokerageLogStatus.VALID,
        )
    return row
