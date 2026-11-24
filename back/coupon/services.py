"""优惠券领域服务：领取、可用匹配、核销与退单返还。

口径：
- `Coupon.total_count` 为发行总量（按领取数计），0 表示不限量；
- `Coupon.used_count` 为当前占用中的核销数（退单返还时回减）；
- 同一用户同一券只能领取一次；
- 折扣/满减券抵扣不超过订单金额，折扣券受 `max_discount` 上限约束；
- 包邮券不抵扣商品金额（运费模型接入前保持 0）。
"""
from decimal import Decimal, ROUND_HALF_UP
import uuid

from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from .models import Coupon, CouponChain, CouponShare, CouponUser, CouponUsageLog
from users.models import user_customer_group_id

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
    if coupon_user.is_locked:
        raise ValueError('优惠券尚未解锁，请先使用券链中的上一张')

    coupon = coupon_user.coupon
    now = _now(now)
    _validate_coupon_window(coupon, now)
    if not group_matches(coupon, coupon_user.user):
        raise ValueError('当前客户分组不可使用该券')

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
    """领取优惠券（并发下按券行锁 + 领取数/分组/每人限领校验）。"""
    now = _now()
    with transaction.atomic():
        coupon = Coupon.objects.select_for_update().filter(pk=coupon_id).first()
        if coupon is None:
            raise ValueError('优惠券不存在')
        _validate_coupon_window(coupon, now)
        if not group_matches(coupon, user):
            raise ValueError('当前客户分组不可领取该券')
        limit = coupon.claim_limit if coupon.claim_limit and coupon.claim_limit > 0 else 1
        mine = CouponUser.objects.filter(user=user, coupon=coupon).count()
        if mine >= limit:
            raise ValueError('已领取过该优惠券' if limit == 1 else f'每人限领 {limit} 张')
        if coupon.total_count > 0:
            claimed = CouponUser.objects.filter(coupon=coupon).count()
            if claimed >= coupon.total_count:
                raise ValueError('优惠券已领完')
        return CouponUser.objects.create(user=user, coupon=coupon)


def available_coupons(user) -> list:
    """可领取的券：有效期内、分组匹配、未达限领、未领完。"""
    now = _now()
    expire_user_coupons(user, now)
    group_id = coupon_group_id(user)
    qs = (
        Coupon.objects.filter(status='active', start_at__lte=now, end_at__gte=now)
        .annotate(claim_count=Count('user_coupons'))
        .order_by('-created_at')
    )
    if group_id:
        qs = qs.filter(Q(customer_group_id=group_id) | Q(customer_group__isnull=True))
    else:
        qs = qs.filter(customer_group__isnull=True)
    counts = dict(
        CouponUser.objects.filter(user=user).values_list('coupon_id').annotate(n=Count('id'))
    )
    return [
        coupon for coupon in qs
        if (coupon.total_count <= 0 or coupon.claim_count < coupon.total_count)
        and counts.get(coupon.pk, 0) < (coupon.claim_limit or 1)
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
        unlock_chain_next(locked)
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

# --- 客户分组 / 发放 / 券链 / 分享 ---

def coupon_group_id(user):
    return user_customer_group_id(user)


def group_matches(coupon, user) -> bool:
    """券限定分组为空表示全部客户；否则仅分组内客户可领取/使用。"""
    if coupon.customer_group_id is None:
        return True
    return coupon.customer_group_id == coupon_group_id(user)


def issue_coupon(user, coupon, *, locked=False) -> CouponUser:
    """后台/券链发券：不校验分组与每人限领，总量不足时拒绝。"""
    with transaction.atomic():
        row = Coupon.objects.select_for_update().get(pk=coupon.pk)
        if row.total_count > 0:
            claimed = CouponUser.objects.filter(coupon=row).count()
            if claimed >= row.total_count:
                raise ValueError(f'优惠券「{row.name}」已发完')
        return CouponUser.objects.create(user=user, coupon=row, is_locked=locked)


def issue_chain(user, chain) -> list:
    """按券链槽位发券：首张可用，其余锁定，使用首张后依次解锁。"""
    if not chain.status:
        raise ValueError('券链已停用')
    slots = list(chain.slots.select_related('coupon').order_by('sort', 'id'))
    if not slots:
        raise ValueError('券链未配置券槽位')
    issued = []
    for index, slot in enumerate(slots):
        issued.append(issue_coupon(user, slot.coupon, locked=index > 0))
    return issued


def unlock_chain_next(coupon_user) -> CouponUser | None:
    """核销券链券后，解锁下一槽位对应的未使用券。"""
    slot = (
        coupon_user.coupon.chain_slots
        .select_related('chain')
        .filter(chain__status=True)
        .order_by('sort', 'id')
        .first()
    )
    if slot is None:
        return None
    chain = slot.chain
    next_slot = (
        chain.slots.select_related('coupon')
        .filter(Q(sort__gt=slot.sort) | Q(sort=slot.sort, id__gt=slot.id))
        .order_by('sort', 'id')
        .first()
    )
    if next_slot is None:
        return None
    target = (
        CouponUser.objects
        .filter(user=coupon_user.user, coupon=next_slot.coupon, status='unused')
        .order_by('created_at', 'id')
        .first()
    )
    if target is None or not target.is_locked:
        return target
    target.is_locked = False
    target.save(update_fields=['is_locked'])
    return target


def create_share(coupon_user, user) -> str:
    """生成分享码；同券同用户复用未领取的分享码。"""
    if coupon_user.user_id != user.pk:
        raise ValueError('只能分享自己的优惠券')
    if coupon_user.status != 'unused':
        raise ValueError('仅未使用的优惠券可分享')
    coupon = coupon_user.coupon
    if not coupon.share_enabled:
        raise ValueError('该优惠券不支持分享')
    existing = CouponShare.objects.filter(coupon_user=coupon_user, claimed_by__isnull=True).first()
    if existing:
        return existing.code
    code = uuid.uuid4().hex[:12]
    CouponShare.objects.create(coupon_user=coupon_user, code=code)
    return code


def claim_share(user, code) -> CouponUser:
    """领取分享券，给分享人记分享奖励积分（需配置 share_reward_points）。"""
    now = _now()
    with transaction.atomic():
        share = (
            CouponShare.objects.select_for_update()
            .select_related('coupon_user__coupon')
            .filter(code=code)
            .first()
        )
        if share is None:
            raise ValueError('分享码不存在')
        if share.claimed_by_id:
            raise ValueError('该分享券已被领取')
        coupon = share.coupon_user.coupon
        if not group_matches(coupon, user):
            raise ValueError('当前客户分组不可领取该券')
        _validate_coupon_window(coupon, now)
        coupon_user = issue_coupon(user, coupon)
        share.claimed_by = user
        share.claimed_at = now
        share.save(update_fields=['claimed_by', 'claimed_at'])
        if coupon.share_reward_points > 0:
            from users.models_p1 import UserIntegralLog

            from water.services import ad_points_balance

            balance = ad_points_balance(share.coupon_user.user)
            UserIntegralLog.objects.create(
                user=share.coupon_user.user, type='earn', source='coupon',
                amount=coupon.share_reward_points,
                balance=balance + coupon.share_reward_points,
                reason=f'分享券奖励：{coupon.name}',
            )
        return coupon_user


def redeem_gift_buckets(coupon_user, user, *, operator='user') -> dict:
    """赠桶券核销：发放水票桶数并置券已使用。"""
    from water.models import TicketType
    from water.services import apply_ticket_change

    now = _now()
    with transaction.atomic():
        locked = (
            CouponUser.objects.select_for_update()
            .select_related('coupon__gift_product')
            .get(pk=coupon_user.pk)
        )
        if locked.user_id != user.pk:
            raise ValueError('优惠券不属于当前用户')
        coupon = locked.coupon
        if coupon.type != 'gift_buckets':
            raise ValueError('该券不是赠桶券')
        if coupon.gift_buckets <= 0 or coupon.gift_product_id is None:
            raise ValueError('赠桶券未配置赠桶数或商品')
        info = evaluate_coupon(locked, Decimal('0'))
        locked.status = 'used'
        locked.used_at = now
        locked.save(update_fields=['status', 'used_at'])
        Coupon.objects.filter(pk=coupon.pk).update(used_count=F('used_count') + 1)
        ticket_log, _ = apply_ticket_change(
            user, coupon.gift_product, coupon.gift_buckets, TicketType.COUPON_GIFT,
            source_type=2, source_id=locked.pk,
            remark=f'赠桶券核销：{coupon.name}',
        )
        return {
            'coupon_user': locked.pk,
            'coupon_name': coupon.name,
            'buckets': coupon.gift_buckets,
            'ticket_log': ticket_log.pk,
            'discount': info['discount'],
        }
