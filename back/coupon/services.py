"""优惠券领域服务：领取、可用匹配、核销与退单返还。

口径：
- `Coupon.total_count` 为发行总量（按领取数计），0 表示不限量；
- `Coupon.used_count` 为当前占用中的核销数（退单返还时回减）；
- 同一用户同一券只能领取一次；
- 折扣/满减券抵扣不超过订单金额，折扣券受 `max_discount` 上限约束；
- 包邮券不抵扣商品金额（运费模型接入前保持 0）。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Count, F
from django.utils import timezone

from .models import Coupon, CouponUser, CouponUsageLog

MONEY = Decimal('0.01')


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(MONEY, rounding=ROUND_HALF_UP)


def _now(now=None):
    return now or timezone.now()


def expire_user_coupons(user, now=None) -> int:
    """把已过有效期的未使用券批量置为 expired。"""
    return CouponUser.objects.filter(
        user=user, status='unused', coupon__end_at__lt=_now(now),
    ).update(status='expired')


def _validate_coupon_window(coupon, now):
    if coupon.status != 'active':
        raise ValueError('优惠券已停用')
    if coupon.start_at > now:
        raise ValueError('优惠券尚未生效')
    if coupon.end_at < now:
        raise ValueError('优惠券已过期')


def evaluate_coupon(coupon_user, order_amount, now=None) -> dict:
    """校验用户券并计算抵扣金额；不可用时抛 ValueError（消息可直接展示）。"""
    if coupon_user.status == 'used':
        raise ValueError('优惠券已使用')
    if coupon_user.status != 'unused':
        raise ValueError('优惠券不可用')

    coupon = coupon_user.coupon
    now = _now(now)
    _validate_coupon_window(coupon, now)

    amount = max(_money(order_amount), Decimal('0'))
    min_amount = _money(coupon.min_order_amount)
    if min_amount > 0 and amount < min_amount:
        raise ValueError(f'订单金额需满¥{min_amount}')

    discount = Decimal('0')
    if coupon.type == 'discount':
        discount = Decimal(str(coupon.value))
    elif coupon.type == 'percentage':
        discount = amount * Decimal(str(coupon.value))
        if coupon.max_discount is not None:
            discount = min(discount, Decimal(str(coupon.max_discount)))
    # free_shipping：运费模型接入前不抵扣商品金额

    discount = min(max(_money(discount), Decimal('0')), amount)
    return {
        'id': coupon_user.pk,
        'name': coupon.name,
        'code': coupon.code,
        'type': coupon.type,
        'value': coupon.value,
        'min_order_amount': coupon.min_order_amount,
        'max_discount': coupon.max_discount,
        'description': coupon.description,
        'end_at': coupon.end_at,
        'order_amount': amount,
        'discount': discount,
        'final_amount': amount - discount,
    }


def list_usable_coupons(user, order_amount) -> list:
    """当前订单金额下可用的券，按抵扣金额降序、到期时间升序。"""
    expire_user_coupons(user)
    candidates = []
    qs = CouponUser.objects.filter(user=user, status='unused').select_related('coupon')
    for coupon_user in qs:
        try:
            candidates.append(evaluate_coupon(coupon_user, order_amount))
        except ValueError:
            continue
    candidates.sort(key=lambda item: (-item['discount'], item['end_at'], item['id']))
    return candidates


def claim_coupon(user, coupon_id) -> CouponUser:
    """领取优惠券（并发下按券行锁 + 领取数校验）。"""
    now = _now()
    with transaction.atomic():
        coupon = Coupon.objects.select_for_update().filter(pk=coupon_id).first()
        if coupon is None:
            raise ValueError('优惠券不存在')
        _validate_coupon_window(coupon, now)
        if CouponUser.objects.filter(user=user, coupon=coupon).exists():
            raise ValueError('已领取过该优惠券')
        if coupon.total_count > 0:
            claimed = CouponUser.objects.filter(coupon=coupon).count()
            if claimed >= coupon.total_count:
                raise ValueError('优惠券已领完')
        return CouponUser.objects.create(user=user, coupon=coupon)


def available_coupons(user) -> list:
    """可领取的券：有效期内、未领取过、未领完。"""
    now = _now()
    expire_user_coupons(user, now)
    claimed_ids = CouponUser.objects.filter(user=user).values_list('coupon_id', flat=True)
    qs = (
        Coupon.objects.filter(status='active', start_at__lte=now, end_at__gte=now)
        .exclude(id__in=claimed_ids)
        .annotate(claim_count=Count('user_coupons'))
        .order_by('-created_at')
    )
    return [
        coupon for coupon in qs
        if coupon.total_count <= 0 or coupon.claim_count < coupon.total_count
    ]


def my_coupons(user, status=None):
    """我的券列表；读取前先按有效期刷新过期状态。"""
    expire_user_coupons(user)
    qs = CouponUser.objects.filter(user=user).select_related('coupon', 'order').order_by('-created_at')
    if status:
        qs = qs.filter(status=status)
    return qs


def consume_coupon(coupon_user, order, order_amount) -> dict:
    """下单核销：锁定用户券 → 复核可用 → 置已用并写使用日志。"""
    with transaction.atomic():
        locked = (
            CouponUser.objects.select_for_update()
            .select_related('coupon')
            .get(pk=coupon_user.pk)
        )
        if locked.status == 'used' and locked.order_id == order.pk:
            log = CouponUsageLog.objects.filter(coupon_user=locked, order=order).first()
            return {
                'id': locked.pk,
                'name': locked.coupon.name,
                'type': locked.coupon.type,
                'discount': log.amount if log else Decimal('0'),
            }
        info = evaluate_coupon(locked, order_amount)
        locked.status = 'used'
        locked.order = order
        locked.used_at = _now()
        locked.save(update_fields=['status', 'order', 'used_at'])
        Coupon.objects.filter(pk=locked.coupon_id).update(used_count=F('used_count') + 1)
        CouponUsageLog.objects.get_or_create(
            coupon_user=locked, order=order, defaults={'amount': info['discount']},
        )
        return info


def restore_order_coupon(order) -> bool:
    """退单/取消订单返还优惠券（幂等，按订单定位）。"""
    with transaction.atomic():
        coupon_user = (
            CouponUser.objects.select_for_update()
            .filter(order=order, status='used')
            .first()
        )
        if coupon_user is None:
            return False
        coupon_user.status = 'unused'
        coupon_user.order = None
        coupon_user.used_at = None
        coupon_user.save(update_fields=['status', 'order', 'used_at'])
        Coupon.objects.filter(pk=coupon_user.coupon_id, used_count__gt=0).update(
            used_count=F('used_count') - 1,
        )
        return True