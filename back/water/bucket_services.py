from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from . import services as water_services
from .models import (
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseContract,
    BucketLifecycleLog,
    BucketState,
    HolderType,
    LeaseBillingStatus,
)


ALLOWED_TRANSITIONS = {
    BucketState.LEASED_IN: {BucketState.FACTORY_STOCK},
    BucketState.FACTORY_STOCK: {BucketState.IN_TRANSIT},
    BucketState.IN_TRANSIT: {BucketState.STORE_STOCK},
    BucketState.STORE_STOCK: {BucketState.WITH_CUSTOMER},
    BucketState.WITH_CUSTOMER: {BucketState.STORE_EMPTY, BucketState.OWED_DEPOSIT},
    BucketState.STORE_EMPTY: {BucketState.RETURN_TRANSIT},
    BucketState.RETURN_TRANSIT: {BucketState.FACTORY_RETURN},
    BucketState.FACTORY_RETURN: {BucketState.RETURNED},
    BucketState.RETURNED: {BucketState.LEASED_IN},
    BucketState.OWED_DEPOSIT: {BucketState.STORE_EMPTY, BucketState.WITH_CUSTOMER},
    BucketState.DAMAGED: set(),
    BucketState.LOST: set(),
}

TERMINAL_STATES = {BucketState.DAMAGED, BucketState.LOST}


def _holder_for_state(bucket, to_state):
    if to_state == BucketState.LEASED_IN:
        return HolderType.LEASE_COMPANY, bucket.lease_company_id or 0
    if to_state in (BucketState.FACTORY_STOCK, BucketState.FACTORY_RETURN):
        return HolderType.FACTORY, bucket.factory_id
    if to_state in (BucketState.IN_TRANSIT, BucketState.RETURN_TRANSIT):
        return HolderType.LOGISTICS, 0
    if to_state in (BucketState.STORE_STOCK, BucketState.STORE_EMPTY):
        return HolderType.STORE, bucket.store_id or 0
    if to_state in (BucketState.WITH_CUSTOMER, BucketState.OWED_DEPOSIT):
        return HolderType.CUSTOMER, bucket.customer_id or 0
    if to_state == BucketState.RETURNED:
        return HolderType.LEASE_COMPANY, bucket.lease_company_id or 0
    return HolderType.UNKNOWN, 0


def _apply_state_timestamps(bucket, to_state, now):
    field_map = {
        BucketState.LEASED_IN: 'lease_in_time',
        BucketState.FACTORY_STOCK: 'factory_stock_time',
        BucketState.IN_TRANSIT: 'depart_from_factory_time',
        BucketState.STORE_STOCK: 'arrive_store_time',
        BucketState.WITH_CUSTOMER: 'deliver_to_customer_time',
        BucketState.STORE_EMPTY: 'return_to_store_time',
        BucketState.RETURN_TRANSIT: 'depart_to_factory_time',
        BucketState.FACTORY_RETURN: 'return_to_factory_time',
        BucketState.RETURNED: 'return_to_lease_time',
    }
    field = field_map.get(to_state)
    if field:
        setattr(bucket, field, now)


def can_transition(current_state, to_state):
    if to_state in TERMINAL_STATES:
        return current_state not in TERMINAL_STATES
    return to_state in ALLOWED_TRANSITIONS.get(current_state, set())


@transaction.atomic
def transition_bucket(
    bucket, to_state, event, *, operator=None, operator_type='system',
    store=None, vehicle_id=0, customer=None, remark='', occurred_at=None,
):
    bucket = BucketInstance.objects.select_for_update().get(pk=bucket.pk)
    if not can_transition(bucket.current_state, to_state):
        raise ValueError(
            f'桶 {bucket.bucket_no} 不允许从 {bucket.get_current_state_display()} '
            f'流转到 {BucketState(to_state).label}'
        )

    now = occurred_at or timezone.now()
    from_state = bucket.current_state
    if store is not None:
        bucket.store = store
    if customer is not None:
        bucket.customer = customer
    holder_type, holder_id = _holder_for_state(bucket, to_state)
    bucket.current_state = to_state
    bucket.current_holder_type = holder_type
    bucket.current_holder_id = holder_id
    _apply_state_timestamps(bucket, to_state, now)
    if to_state == BucketState.LEASED_IN:
        bucket.current_cycle_start = now
    if to_state == BucketState.RETURNED:
        bucket.cycle_count += 1
    bucket.save()

    log = BucketLifecycleLog.objects.create(
        bucket=bucket, from_state=from_state, to_state=to_state,
        event=event, operator=operator, operator_type=operator_type,
        store=store or bucket.store, vehicle_id=vehicle_id,
        customer=customer or bucket.customer, remark=remark,
        occurred_at=now,
    )
    return bucket, log


@transaction.atomic
def mark_damaged(bucket, *, event='破损登记', operator=None, remark=''):
    return transition_bucket(
        bucket, BucketState.DAMAGED, event,
        operator=operator, operator_type='admin', remark=remark,
    )


@transaction.atomic
def mark_lost(bucket, *, event='丢失登记', operator=None, remark=''):
    return transition_bucket(
        bucket, BucketState.LOST, event,
        operator=operator, operator_type='admin', remark=remark,
    )


@transaction.atomic
def register_bucket_batch(
    company, *, count, contract=None, prefix='BK', spec='17L',
    product=None, factory_id=0, start_date=None,
):
    if count <= 0:
        raise ValueError('登记桶数必须大于 0')
    company = type(company).objects.select_for_update().get(pk=company.pk)
    day = start_date or timezone.localdate()
    stamp = day.strftime('%Y%m%d')
    base = f'{prefix}{stamp}'
    seq = BucketInstance.objects.filter(bucket_no__startswith=base).count() + 1
    unit_price = contract.unit_price_daily if contract else 0
    created = []
    for _ in range(count):
        while True:
            bucket_no = f'{base}{seq:05d}'
            seq += 1
            if not BucketInstance.objects.filter(bucket_no=bucket_no).exists():
                break
        created.append(BucketInstance(
            bucket_no=bucket_no, bucket_code=bucket_no, spec=spec,
            lease_company=company, lease_contract=contract,
            lease_batch_no=contract.contract_no if contract else '',
            lease_unit_price=unit_price, product=product,
            factory_id=factory_id, current_state=BucketState.LEASED_IN,
            current_holder_type=HolderType.LEASE_COMPANY,
            current_holder_id=company.pk, lease_in_time=timezone.now(),
            current_cycle_start=timezone.now(),
        ))
    BucketInstance.objects.bulk_create(created)
    company.total_leased += count
    company.current_holding += count
    company.save(update_fields=['total_leased', 'current_holding', 'updated_at'])
    return created


def lease_billing_amount(contract, period_start, period_end):
    if period_end < period_start:
        raise ValueError('账期结束不能早于开始')
    buckets = BucketInstance.objects.filter(lease_contract=contract).filter(
        Q(lease_in_time__date__lte=period_end) &
        (Q(return_to_lease_time__isnull=True) | Q(return_to_lease_time__date__gte=period_start))
    )
    count = buckets.count()
    days = (period_end - period_start).days + 1
    amount = count * days * contract.unit_price_daily
    return count, days, amount


@transaction.atomic
def generate_lease_billing(contract, period_start, period_end, *, remark=''):
    count, days, amount = lease_billing_amount(contract, period_start, period_end)
    billing, _ = BucketLeaseBilling.objects.update_or_create(
        contract=contract, period_start=period_start, period_end=period_end,
        defaults={
            'leased_count': count, 'billable_days': days,
            'unit_price_daily': contract.unit_price_daily,
            'amount': amount, 'status': LeaseBillingStatus.PENDING,
            'remark': remark,
        },
    )
    return billing


def bucket_state_summary(company=None):
    qs = BucketInstance.objects.all()
    if company is not None:
        qs = qs.filter(lease_company=company)
    summary = {}
    for row in qs.values('current_state').annotate(total=Count('id')):
        summary[BucketState(row['current_state']).label] = row['total']
    return summary


def find_bucket(code):
    code = (code or '').strip()
    if not code:
        return None
    return BucketInstance.objects.select_related(
        'lease_company', 'store', 'customer', 'product',
    ).filter(Q(bucket_no=code) | Q(bucket_code=code)).first()


@transaction.atomic
def batch_empty_return(
    bucket_codes, *, customer, store=None, operator=None, refund_deposit=True,
    refund_unit_price=Decimal('30.00'), remark='', occurred_at=None,
):
    codes = list(dict.fromkeys(c for c in (bucket_codes or []) if c))
    if not codes:
        raise ValueError('请提供回收的空桶编号')
    buckets = list(BucketInstance.objects.select_for_update().filter(
        Q(bucket_no__in=codes) | Q(bucket_code__in=codes),
    ))
    found = {bucket.bucket_no: bucket for bucket in buckets}
    found.update({bucket.bucket_code: bucket for bucket in buckets if bucket.bucket_code})
    missing = [code for code in codes if code not in found]
    if missing:
        raise ValueError(f'桶编号不存在：{", ".join(missing)}')
    unique_buckets = {bucket.pk: bucket for bucket in found.values()}.values()

    returnable = {BucketState.WITH_CUSTOMER, BucketState.OWED_DEPOSIT}
    refund_count = 0
    for bucket in unique_buckets:
        if bucket.current_state not in returnable:
            raise ValueError(
                f'桶 {bucket.bucket_no} 当前为 {bucket.get_current_state_display()}，不能回收'
            )
        if bucket.customer_id and bucket.customer_id != customer.pk:
            raise ValueError(f'桶 {bucket.bucket_no} 不属于该客户')
        if bucket.current_state == BucketState.WITH_CUSTOMER:
            refund_count += 1

    deposit_log = None
    if refund_deposit and refund_count:
        deposit_log = water_services.refund_deposit(
            customer, count=refund_count, amount=refund_unit_price * refund_count,
            operator=getattr(operator, 'username', '') or 'system',
            remark=remark or f'空桶回收 {refund_count} 桶押金退款',
        )

    returned = []
    for bucket in unique_buckets:
        bucket, log = transition_bucket(
            bucket, BucketState.STORE_EMPTY, '空桶回收',
            operator=operator, operator_type='delivery', store=store,
            customer=customer, remark=remark, occurred_at=occurred_at,
        )
        returned.append({'bucket': bucket, 'log': log})
    return {
        'returned': returned,
        'refund_count': refund_count if refund_deposit else 0,
        'deposit_log': deposit_log,
    }


BILLING_TRANSITIONS = {
    LeaseBillingStatus.PENDING: {LeaseBillingStatus.CONFIRMED, LeaseBillingStatus.VOID},
    LeaseBillingStatus.CONFIRMED: {LeaseBillingStatus.PAID, LeaseBillingStatus.VOID},
    LeaseBillingStatus.PAID: set(),
    LeaseBillingStatus.VOID: set(),
}


@transaction.atomic
def update_lease_billing_status(billing, to_status, *, operator='', remark=''):
    billing = BucketLeaseBilling.objects.select_for_update().get(pk=billing.pk)
    if to_status not in BILLING_TRANSITIONS.get(billing.status, set()):
        raise ValueError(
            f'账单不允许从 {billing.get_status_display()} 变更为 '
            f'{LeaseBillingStatus(to_status).label}'
        )
    billing.status = to_status
    if remark:
        billing.remark = f'{billing.remark} | {remark}'.strip(' |')
    billing.save(update_fields=['status', 'remark', 'updated_at'])
    return billing