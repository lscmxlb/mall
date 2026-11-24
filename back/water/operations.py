from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from . import services
from .models import (
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    BucketInstance,
    BucketState,
    DebtStatus,
    DepositLog,
    DepositLogType,
    DepositStatus,
    HolderType,
    TicketAccount,
    TicketAccountStatus,
    TicketLog,
    TicketType,
)
from .user_helpers import user_display_name, user_phone

User = get_user_model()


def _money(value):
    return str((value or Decimal('0')).quantize(Decimal('0.01')))


def _range(start_value, end_value):
    today = timezone.localdate()
    try:
        end = date.fromisoformat(end_value) if end_value else today
    except (TypeError, ValueError):
        raise ValueError('结束日期格式应为 YYYY-MM-DD')
    try:
        start = date.fromisoformat(start_value) if start_value else end.replace(day=1)
    except (TypeError, ValueError):
        raise ValueError('开始日期格式应为 YYYY-MM-DD')
    if start > end:
        raise ValueError('开始日期不能晚于结束日期')
    if (end - start).days > 366:
        raise ValueError('查询区间不能超过 366 天')
    return start, end


def _account_row(account):
    return {
        'id': account.pk,
        'ticket_no': account.ticket_no,
        'product_id': account.product_id,
        'product_name': account.product.title if account.product else '通用水票',
        'total_buckets': account.total_buckets,
        'used_buckets': account.used_buckets,
        'remaining_buckets': account.remaining_buckets,
        'status': account.status,
        'status_display': account.get_status_display(),
        'valid_start': account.valid_start,
        'valid_end': account.valid_end,
    }


def _order_row(order):
    return {
        'id': order.pk,
        'order_sn': order.order_sn,
        'user_id': order.user_id,
        'user_name': order.user.username if order.user_id else '',
        'product_name': order.product_name,
        'address_name': order.address_name,
        'address_phone': order.address_phone,
        'status': order.status,
        'status_display': order.get_status_display(),
        'delivery_type': order.delivery_type,
        'delivery_type_display': order.get_delivery_type_display(),
        'total_buckets': order.total_buckets,
        'pickup_code': order.pickup_code,
        'delivery_fee': _money(order.delivery_fee),
        'deposit_amount': _money(order.deposit_amount),
        'total_amount': _money(order.total_amount),
        'created_at': order.created_at,
        'verify_time': order.verify_time,
    }


def _verify_row(record):
    order = record.delivery_order
    return {
        'id': record.pk,
        'user_id': record.user_id,
        'user_name': record.user.username if record.user_id else '',
        'ticket_account_id': record.ticket_account_id,
        'product_name': (
            record.ticket_account.product.title
            if record.ticket_account and record.ticket_account.product else '通用水票'
        ),
        'verify_type': record.verify_type,
        'verify_type_display': record.get_verify_type_display(),
        'verify_buckets': record.verify_buckets,
        'verify_code': record.verify_code,
        'store_name': record.store.name if record.store else '',
        'delivery_order_id': record.delivery_order_id,
        'order_sn': order.order_sn if order else '',
        'verify_by_name': record.verify_by.username if record.verify_by else '',
        'verify_time': record.verify_time,
    }


def _user_row(user, orders, verifies):
    accounts = list(user.water_ticket_accounts.all())
    paid_deposits = [
        row for row in user.water_bucket_deposits.all()
        if row.status == DepositStatus.PAID
    ]
    refunded = -sum(
        row.bucket_count for row in user.water_deposit_logs.all()
        if row.type == DepositLogType.REFUND and row.bucket_count < 0
    )
    paid = sum(row.deposit_count for row in paid_deposits)
    pending_debts = [
        row for row in user.water_bucket_debts.all()
        if row.status == DebtStatus.PENDING
    ]
    credits = list(user.water_bucket_credits.all())
    return {
        'id': user.pk,
        'username': user.username,
        'name': user_display_name(user),
        'phone': user_phone(user),
        'accounts': [_account_row(account) for account in accounts],
        'remaining_buckets': sum(account.remaining_buckets for account in accounts),
        'deposit': {
            'paid_buckets': paid,
            'refunded_buckets': refunded,
            'remaining_buckets': max(0, paid - refunded),
            'paid_amount': _money(sum(row.paid_amount for row in paid_deposits)),
        },
        'pending_debt_buckets': sum(row.debt_buckets for row in pending_debts),
        'pending_debt_amount': _money(sum(row.debt_amount for row in pending_debts)),
        'credit_available': sum(max(0, row.credit_total - row.credit_used) for row in credits),
        'latest_orders': [_order_row(order) for order in orders[:5]],
        'latest_verifies': [_verify_row(record) for record in verifies[:5]],
    }


def redemption_lookup(keyword):
    keyword = (keyword or '').strip()
    if not keyword:
        return {
            'keyword': '',
            'users': [],
            'accounts': [],
            'orders': [],
            'verifies': [],
        }

    from water_delivery.models import DeliveryOrder, TicketVerify

    user_ids = set(
        User.objects.filter(
            Q(username__icontains=keyword)
            | Q(first_name__icontains=keyword)
            | Q(last_name__icontains=keyword)
            | Q(email__icontains=keyword)
            | Q(admin_profile__phone__icontains=keyword)
        ).values_list('pk', flat=True)
    )
    ticket_accounts = TicketAccount.objects.filter(
        ticket_no__icontains=keyword,
    )
    user_ids.update(ticket_accounts.values_list('user_id', flat=True))

    matched_orders_qs = DeliveryOrder.objects.select_related('user').filter(
        Q(order_sn__icontains=keyword)
        | Q(pickup_code=keyword)
        | Q(address_phone__icontains=keyword)
        | Q(address_name__icontains=keyword)
    )
    user_ids.update(matched_orders_qs.values_list('user_id', flat=True))
    matched_orders = list(matched_orders_qs.order_by('-created_at')[:20])

    users = list(
        User.objects.filter(pk__in=user_ids)
        .select_related('admin_profile')
        .prefetch_related(
            'water_ticket_accounts__product',
            'water_bucket_deposits',
            'water_deposit_logs',
            'water_bucket_debts',
            'water_bucket_credits',
        )
        .order_by('-id')[:20]
    )
    selected_ids = [user.pk for user in users]

    accounts = list(
        TicketAccount.objects.select_related('user', 'product')
        .filter(Q(user_id__in=selected_ids) | Q(ticket_no__icontains=keyword))
        .order_by('-id')[:50]
    )

    recent_orders = list(
        DeliveryOrder.objects.select_related('user')
        .filter(user_id__in=selected_ids)
        .order_by('-created_at')[:200]
    )
    orders_by_user = defaultdict(list)
    for order in recent_orders:
        orders_by_user[order.user_id].append(order)

    verifies = list(
        TicketVerify.objects.select_related(
            'user', 'ticket_account__product', 'store', 'verify_by', 'delivery_order',
        ).filter(
            Q(user_id__in=selected_ids) | Q(verify_code=keyword)
        ).order_by('-verify_time')[:100]
    )
    verifies_by_user = defaultdict(list)
    for record in verifies:
        verifies_by_user[record.user_id].append(record)

    return {
        'keyword': keyword,
        'users': [
            _user_row(
                user,
                orders_by_user.get(user.pk, []),
                verifies_by_user.get(user.pk, []),
            )
            for user in users
        ],
        'accounts': [_account_row(account) for account in accounts],
        'orders': [_order_row(order) for order in matched_orders],
        'verifies': [_verify_row(record) for record in verifies[:20]],
    }


@transaction.atomic
def redeem_tickets(
    *, account_id, buckets, delivery_order_id=None, verify_type=None,
    verify_code='', store_id=None, deposit_count=None,
    consume_vehicle_stock=False, bucket_nos=None, operator=None, remark='后台核销',
):
    from water_delivery.models import DeliveryOrder, TicketVerify, VerifyType

    account = (
        TicketAccount.objects.select_for_update()
        .select_related('user', 'product')
        .filter(pk=account_id)
        .first()
    )
    if account is None:
        raise ValueError('水票账户不存在')
    if buckets <= 0:
        raise ValueError('核销桶数必须大于 0')

    if delivery_order_id:
        order = (
            DeliveryOrder.objects.select_for_update()
            .select_related('user', 'store', 'product', 'vehicle')
            .filter(pk=delivery_order_id)
            .first()
        )
        if order is None:
            raise ValueError('配送单不存在')
        if order.user_id != account.user_id:
            raise ValueError('水票账户与配送单客户不一致')
        from water_delivery.services import verify_order

        record, created = verify_order(
            order,
            operator=operator,
            ticket_account=account,
            verify_buckets=buckets,
            verify_type=verify_type,
            verify_code=verify_code,
            deposit_count=deposit_count,
            consume_vehicle_stock=consume_vehicle_stock,
            bucket_nos=bucket_nos,
        )
        return record, created

    today = timezone.localdate()
    if account.status == TicketAccountStatus.EXPIRED:
        raise ValueError('水票账户已过期')
    if account.valid_end and account.valid_end < today:
        raise ValueError(f'水票已于 {account.valid_end} 过期')
    if account.remaining_buckets < buckets:
        raise ValueError(
            f'水票余额不足：剩余 {account.remaining_buckets} 桶，本次核销 {buckets} 桶'
        )

    store = None
    if store_id:
        from store.models import Store
        store = Store.objects.filter(pk=store_id).first()

    codes = list(dict.fromkeys(code for code in (bucket_nos or []) if code))
    if codes:
        from water import bucket_services
        from water.models import BucketInstance as BucketModel

        bucket_rows = list(BucketModel.objects.select_for_update().filter(
            Q(bucket_no__in=codes) | Q(bucket_code__in=codes),
        ))
        found = {bucket.bucket_no: bucket for bucket in bucket_rows}
        found.update({
            bucket.bucket_code: bucket
            for bucket in bucket_rows if bucket.bucket_code
        })
        missing = [code for code in codes if code not in found]
        if missing:
            raise ValueError(f'桶编号不存在：{", ".join(missing)}')
        for bucket in {bucket.pk: bucket for bucket in found.values()}.values():
            if bucket.current_state == BucketState.WITH_CUSTOMER and bucket.customer_id == account.user_id:
                continue
            if bucket.current_state != BucketState.STORE_STOCK:
                raise ValueError(
                    f'桶 {bucket.bucket_no} 当前为 {bucket.get_current_state_display()}，不能出库核销'
                )
            bucket_services.transition_bucket(
                bucket, BucketState.WITH_CUSTOMER, '后台核销',
                operator=operator, operator_type='admin', store=store,
                customer=account.user,
                remark=remark,
            )

    services.verify_ticket(
        account.user, account.product, buckets,
        remark=remark or f'后台核销 {account.user.username}',
    )
    record = TicketVerify.objects.create(
        user=account.user,
        ticket_account=account,
        verify_type=verify_type or VerifyType.PICKUP,
        store=store,
        verify_buckets=buckets,
        verify_code=verify_code,
        verify_by=operator,
    )
    return record, True


def water_report(start_value=None, end_value=None):
    from water_delivery.models import (
        DeliveryOrder,
        DeliveryStatus,
        DeliveryType,
        VehicleInventory,
    )

    start, end = _range(start_value, end_value)
    today = timezone.localdate()

    ticket_logs = TicketLog.objects.filter(created_at__date__range=(start, end))
    issued = ticket_logs.filter(
        type__in=[TicketType.BUY, TicketType.GIFT, TicketType.COUPON_GIFT],
    ).aggregate(total=Sum('change_buckets'))['total'] or 0
    redeemed = -(ticket_logs.filter(type=TicketType.VERIFY).aggregate(
        total=Sum('change_buckets'),
    )['total'] or 0)
    refunded_tickets = -(ticket_logs.filter(type=TicketType.REFUND).aggregate(
        total=Sum('change_buckets'),
    )['total'] or 0)
    adjusted = ticket_logs.filter(type=TicketType.ADMIN_ADJUST).aggregate(
        total=Sum('change_buckets'),
    )['total'] or 0

    ticket_summary = TicketAccount.objects.aggregate(
        account_count=Count('id'),
        total_buckets=Sum('total_buckets'),
        used_buckets=Sum('used_buckets'),
        remaining_buckets=Sum('remaining_buckets'),
        prepaid_delivery_buckets=Sum('prepaid_delivery_buckets'),
    )

    paid_deposits = BucketDeposit.objects.filter(
        status=DepositStatus.PAID,
        paid_time__date__range=(start, end),
    )
    deposit_paid = paid_deposits.aggregate(
        buckets=Sum('deposit_count'),
        amount=Sum('paid_amount'),
    )
    refund_logs = DepositLog.objects.filter(
        type=DepositLogType.REFUND,
        created_at__date__range=(start, end),
    )
    deposit_refund = refund_logs.aggregate(
        buckets=Sum('bucket_count'),
        amount=Sum('amount'),
    )
    paid_all = BucketDeposit.objects.filter(
        status=DepositStatus.PAID,
    ).aggregate(total=Sum('deposit_count'))['total'] or 0
    refund_all = DepositLog.objects.filter(
        type=DepositLogType.REFUND,
    ).aggregate(total=Sum('bucket_count'))['total'] or 0
    pending_debts = BucketDebt.objects.filter(status=DebtStatus.PENDING)
    pending_debt = pending_debts.aggregate(
        buckets=Sum('debt_buckets'),
        amount=Sum('debt_amount'),
    )

    deliveries = DeliveryOrder.objects.filter(created_at__date__range=(start, end))
    delivery_summary = deliveries.aggregate(
        order_count=Count('id'),
        buckets=Sum('total_buckets'),
        delivery_fee=Sum('delivery_fee'),
        floor_fee=Sum('floor_fee'),
        deposit_amount=Sum('deposit_amount'),
        total_amount=Sum('total_amount'),
    )
    verified = DeliveryOrder.objects.filter(
        status=DeliveryStatus.VERIFIED,
        verify_time__date__range=(start, end),
    )
    verify_summary = verified.aggregate(
        order_count=Count('id'),
        buckets=Sum('total_buckets'),
    )

    status_counts = {
        row['status']: row for row in deliveries.values('status').annotate(
            count=Count('id'),
            buckets=Sum('total_buckets'),
        )
    }
    by_status = []
    for value, label in DeliveryStatus.CHOICES:
        row = status_counts.get(value, {})
        by_status.append({
            'status': value,
            'label': label,
            'count': row.get('count', 0),
            'buckets': row.get('buckets', 0),
        })

    type_counts = {
        row['delivery_type']: row for row in deliveries.values('delivery_type').annotate(
            count=Count('id'),
            buckets=Sum('total_buckets'),
        )
    }
    by_type = []
    for value, label in DeliveryType.CHOICES:
        row = type_counts.get(value, {})
        by_type.append({
            'delivery_type': value,
            'label': label,
            'count': row.get('count', 0),
            'buckets': row.get('buckets', 0),
        })

    top_products = list(
        deliveries.values('product_id', 'product_name').annotate(
            count=Count('id'),
            buckets=Sum('total_buckets'),
        ).order_by('-buckets')[:10]
    )
    for row in top_products:
        row['product_name'] = row['product_name'] or '未指定商品'

    state_counts = {
        row['current_state']: row['count']
        for row in BucketInstance.objects.values('current_state').annotate(count=Count('id'))
    }
    by_state = [
        {'state': value, 'label': label, 'count': state_counts.get(value, 0)}
        for value, label in BucketState.choices
    ]
    holder_counts = {
        row['current_holder_type']: row['count']
        for row in BucketInstance.objects.values('current_holder_type').annotate(count=Count('id'))
    }
    by_holder = [
        {'holder_type': value, 'label': label, 'count': holder_counts.get(value, 0)}
        for value, label in HolderType.choices
    ]
    vehicle_summary = VehicleInventory.objects.aggregate(
        stock=Sum('current_stock'),
        empty=Sum('empty_current'),
    )

    ticket_daily = {
        row['day']: row for row in ticket_logs.annotate(day=TruncDate('created_at')).values('day').annotate(
            issued=Sum(
                'change_buckets',
                filter=Q(type__in=[TicketType.BUY, TicketType.GIFT, TicketType.COUPON_GIFT]),
            ),
            redeemed=Sum('change_buckets', filter=Q(type=TicketType.VERIFY)),
        )
    }
    delivery_daily = {
        row['day']: row for row in deliveries.annotate(day=TruncDate('created_at')).values('day').annotate(
            orders=Count('id'),
            buckets=Sum('total_buckets'),
            fee=Sum('delivery_fee'),
        )
    }
    daily = []
    for day in sorted(set(ticket_daily) | set(delivery_daily)):
        t_row = ticket_daily.get(day, {})
        d_row = delivery_daily.get(day, {})
        daily.append({
            'date': day.isoformat(),
            'ticket_issued': t_row.get('issued') or 0,
            'ticket_redeemed': -(t_row.get('redeemed') or 0),
            'delivery_orders': d_row.get('orders') or 0,
            'delivery_buckets': d_row.get('buckets') or 0,
            'delivery_fee': _money(d_row.get('fee')),
        })

    return {
        'range': {'start': start.isoformat(), 'end': end.isoformat()},
        'tickets': {
            'issued': issued,
            'redeemed': redeemed,
            'refunded': refunded_tickets,
            'adjusted': adjusted,
            'account_count': ticket_summary.get('account_count') or 0,
            'total_buckets': ticket_summary.get('total_buckets') or 0,
            'used_buckets': ticket_summary.get('used_buckets') or 0,
            'remaining_buckets': ticket_summary.get('remaining_buckets') or 0,
            'prepaid_delivery_buckets': ticket_summary.get('prepaid_delivery_buckets') or 0,
            'expired_accounts': TicketAccount.objects.filter(
                status=TicketAccountStatus.EXPIRED,
            ).count(),
            'expiring_soon': TicketAccount.objects.filter(
                status=TicketAccountStatus.ACTIVE,
                valid_end__gte=today,
                valid_end__lte=today + timedelta(days=7),
            ).count(),
        },
        'deposits': {
            'paid_buckets': deposit_paid.get('buckets') or 0,
            'paid_amount': _money(deposit_paid.get('amount')),
            'refunded_buckets': -(deposit_refund.get('buckets') or 0),
            'refunded_amount': _money(-(deposit_refund.get('amount') or 0)),
            'remaining_buckets': max(0, paid_all + refund_all),
            'pending_debt_buckets': pending_debt.get('buckets') or 0,
            'pending_debt_amount': _money(pending_debt.get('amount')),
        },
        'deliveries': {
            'order_count': delivery_summary.get('order_count') or 0,
            'buckets': delivery_summary.get('buckets') or 0,
            'delivery_fee': _money(delivery_summary.get('delivery_fee')),
            'floor_fee': _money(delivery_summary.get('floor_fee')),
            'deposit_amount': _money(delivery_summary.get('deposit_amount')),
            'total_amount': _money(delivery_summary.get('total_amount')),
            'verified_count': verify_summary.get('order_count') or 0,
            'verified_buckets': verify_summary.get('buckets') or 0,
            'by_status': by_status,
            'by_type': by_type,
            'top_products': top_products,
        },
        'buckets': {
            'by_state': by_state,
            'by_holder': by_holder,
            'vehicle_stock': vehicle_summary.get('stock') or 0,
            'vehicle_empty': vehicle_summary.get('empty') or 0,
        },
        'daily': daily,
    }


def bucket_reconciliation():
    from water_delivery.models import VehicleInventory

    paid_all = BucketDeposit.objects.filter(
        status=DepositStatus.PAID,
    ).aggregate(total=Sum('deposit_count'))['total'] or 0
    refund_all = DepositLog.objects.filter(
        type=DepositLogType.REFUND,
    ).aggregate(total=Sum('bucket_count'))['total'] or 0
    deposit_remaining = max(0, paid_all + refund_all)
    pending_debts = BucketDebt.objects.filter(status=DebtStatus.PENDING)
    pending_debt = pending_debts.aggregate(
        buckets=Sum('debt_buckets'),
        amount=Sum('debt_amount'),
    )

    state_counts = {
        row['current_state']: row['count']
        for row in BucketInstance.objects.values('current_state').annotate(count=Count('id'))
    }
    holder_counts = {
        row['current_holder_type']: row['count']
        for row in BucketInstance.objects.values('current_holder_type').annotate(count=Count('id'))
    }
    by_state = [
        {'state': value, 'label': label, 'count': state_counts.get(value, 0)}
        for value, label in BucketState.choices
    ]
    by_holder = [
        {'holder_type': value, 'label': label, 'count': holder_counts.get(value, 0)}
        for value, label in HolderType.choices
    ]

    customer_held = state_counts.get(BucketState.WITH_CUSTOMER, 0)
    customer_diff = customer_held - deposit_remaining

    log_stats = {
        row['account_id']: row
        for row in TicketLog.objects.values('account_id').annotate(
            positive=Sum('change_buckets', filter=Q(change_buckets__gt=0)),
            negative=Sum('change_buckets', filter=Q(change_buckets__lt=0)),
            log_count=Count('id'),
        )
    }
    mismatch_count = 0
    mismatches = []
    account_count = 0
    for account in TicketAccount.objects.select_related('user', 'product').iterator(chunk_size=500):
        account_count += 1
        stat = log_stats.get(account.pk, {})
        expected_total = stat.get('positive') or 0
        expected_used = -(stat.get('negative') or 0)
        expected_remaining = expected_total - expected_used
        if (
            account.total_buckets != expected_total
            or account.used_buckets != expected_used
            or account.remaining_buckets != expected_remaining
        ):
            mismatch_count += 1
            if len(mismatches) < 50:
                mismatches.append({
                    'account_id': account.pk,
                    'user_id': account.user_id,
                    'user_name': account.user.username,
                    'product_name': account.product.title if account.product else '通用水票',
                    'actual': {
                        'total_buckets': account.total_buckets,
                        'used_buckets': account.used_buckets,
                        'remaining_buckets': account.remaining_buckets,
                    },
                    'expected': {
                        'total_buckets': expected_total,
                        'used_buckets': expected_used,
                        'remaining_buckets': expected_remaining,
                    },
                    'diff': {
                        'total_buckets': account.total_buckets - expected_total,
                        'used_buckets': account.used_buckets - expected_used,
                        'remaining_buckets': account.remaining_buckets - expected_remaining,
                    },
                    'log_count': stat.get('log_count') or 0,
                })

    vehicle_summary = VehicleInventory.objects.aggregate(
        stock=Sum('current_stock'),
        empty=Sum('empty_current'),
    )
    vehicles = [
        {
            'id': row.pk,
            'vehicle_id': row.vehicle_id,
            'vehicle_plate': row.vehicle.plate_no,
            'product_key': row.product_key,
            'product_name': row.product_name or '空桶',
            'current_stock': row.current_stock,
            'empty_current': row.empty_current,
        }
        for row in VehicleInventory.objects.select_related('vehicle').order_by(
            'vehicle__plate_no', 'product_key',
        )[:200]
    ]

    return {
        'generated_at': timezone.now(),
        'summary': {
            'account_count': account_count,
            'ticket_remaining_buckets': TicketAccount.objects.aggregate(
                total=Sum('remaining_buckets'),
            )['total'] or 0,
            'ticket_mismatch_count': mismatch_count,
            'customer_held_buckets': customer_held,
            'deposit_paid_buckets': paid_all,
            'deposit_refunded_buckets': -refund_all,
            'deposit_remaining_buckets': deposit_remaining,
            'customer_deposit_diff': customer_diff,
            'pending_debt_buckets': pending_debt.get('buckets') or 0,
            'pending_debt_amount': _money(pending_debt.get('amount')),
            'store_stock': state_counts.get(BucketState.STORE_STOCK, 0),
            'store_empty': state_counts.get(BucketState.STORE_EMPTY, 0),
            'vehicle_stock': vehicle_summary.get('stock') or 0,
            'vehicle_empty': vehicle_summary.get('empty') or 0,
        },
        'by_state': by_state,
        'by_holder': by_holder,
        'mismatches': mismatches,
        'vehicles': vehicles,
    }