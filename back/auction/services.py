"""竞价拍卖服务（M4-11）：场次/拍品/出价/保证金/结标。"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone

from core.services import next_number

from .models import AuctionHold, AuctionOffer, AuctionTopic, Bid, Buyer, Seller

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _ensure_enabled():
    if not getattr(settings, 'AUCTION_ENABLED', True):
        raise ValueError('竞价拍卖模块未启用')


def create_buyer(*, name, contact='', phone='', deposit_balance=0, partner=None):
    _ensure_enabled()
    name = (name or '').strip()
    if not name:
        raise ValueError('买方名称不能为空')
    return Buyer.objects.update_or_create(
        name=name,
        defaults={
            'contact': contact, 'phone': phone,
            'deposit_balance': Decimal(deposit_balance or 0), 'partner': partner,
            'is_active': True,
        },
    )[0]


def create_seller(*, name, contact='', phone='', partner=None):
    _ensure_enabled()
    name = (name or '').strip()
    if not name:
        raise ValueError('卖方名称不能为空')
    return Seller.objects.update_or_create(
        name=name,
        defaults={'contact': contact, 'phone': phone, 'partner': partner, 'is_active': True},
    )[0]


def create_topic(*, name, auction_type=AuctionTopic.AuctionType.ENGLISH, seller=None,
                 description='', deposit=0, min_increment=1, starts_at=None,
                 ends_at=None, operator=None):
    _ensure_enabled()
    if not (name or '').strip():
        raise ValueError('场次名称不能为空')
    if auction_type not in AuctionTopic.AuctionType.values:
        raise ValueError('拍卖方式不合法')
    if starts_at and ends_at and ends_at <= starts_at:
        raise ValueError('截止时间必须晚于开始时间')
    return AuctionTopic.objects.create(
        code=next_number('auction_topic'), name=name.strip()[:200],
        description=description or '', auction_type=auction_type, seller=seller,
        deposit=Decimal(deposit or 0), min_increment=Decimal(min_increment or 1),
        starts_at=starts_at, ends_at=ends_at, created_by=operator,
    )


def create_offer(topic, *, name, quantity=1, uom='', start_price=0, reserve_price=0,
                 description=''):
    _ensure_enabled()
    if not (name or '').strip():
        raise ValueError('拍品名称不能为空')
    if topic.status != AuctionTopic.Status.DRAFT:
        raise ValueError('仅草稿场次可以添加拍品')
    offer = AuctionOffer.objects.create(
        topic=topic, code=next_number('auction_offer'), name=name.strip()[:200],
        description=description or '', quantity=Decimal(quantity or 0),
        uom=(uom or '')[:20], start_price=Decimal(start_price or 0),
        reserve_price=Decimal(reserve_price or 0),
        current_price=Decimal(start_price or 0),
    )
    return offer


@transaction.atomic
def start_topic(topic, *, starts_at=None, ends_at=None, operator=None):
    """开始场次：命中审批策略时先停在草稿等审批，通过后由回调开拍。"""
    _ensure_enabled()
    topic = AuctionTopic.objects.select_for_update().get(pk=topic.pk)
    if topic.status == AuctionTopic.Status.ACTIVE:
        return topic
    if topic.status != AuctionTopic.Status.DRAFT:
        raise ValueError('仅草稿场次可以开始')
    if not topic.offers.exists():
        raise ValueError('场次没有拍品')
    now = timezone.now()
    starts_at = starts_at or topic.starts_at or now
    ends_at = ends_at or topic.ends_at or (starts_at + timedelta(days=1))
    if ends_at <= starts_at:
        raise ValueError('截止时间必须晚于开始时间')

    from workflow.services import request_approval

    record = request_approval(
        'auction_topic', topic, operator=operator,
        ctx={'amount': str(topic.deposit)},
    )
    if record is not None and record.status == 'pending':
        topic.starts_at = starts_at
        topic.ends_at = ends_at
        topic.save(update_fields=['starts_at', 'ends_at', 'updated_at'])
        return topic
    return _do_start_topic(topic, starts_at=starts_at, ends_at=ends_at)


def _do_start_topic(topic, *, starts_at=None, ends_at=None):
    topic = AuctionTopic.objects.select_for_update().get(pk=topic.pk)
    if topic.status == AuctionTopic.Status.ACTIVE:
        return topic
    if topic.status != AuctionTopic.Status.DRAFT:
        raise ValueError('仅草稿场次可以开始')
    if not topic.offers.exists():
        raise ValueError('场次没有拍品')
    now = timezone.now()
    topic.status = AuctionTopic.Status.ACTIVE
    topic.starts_at = starts_at or topic.starts_at or now
    topic.ends_at = ends_at or topic.ends_at or (topic.starts_at + timedelta(days=1))
    topic.save(update_fields=['status', 'starts_at', 'ends_at', 'updated_at'])
    return topic


def topic_approval_handler(action, record, operator):
    """拍卖场次开始审批回调：通过=开拍；驳回=保持草稿。"""
    topic = record.content_object
    if topic is None or action != 'approved':
        return
    if topic.status == AuctionTopic.Status.DRAFT:
        _do_start_topic(topic)


def _ensure_open(topic):
    if topic.status != AuctionTopic.Status.ACTIVE:
        raise ValueError('场次未在进行中')
    now = timezone.now()
    if topic.starts_at and now < topic.starts_at:
        raise ValueError('场次尚未开始')
    if topic.ends_at and now > topic.ends_at:
        raise ValueError('场次已截止')


def _has_bid(offer, buyer):
    return Bid.objects.filter(
        offer=offer, buyer=buyer,
    ).exclude(status=Bid.Status.CANCELLED).exists()


# ---------------------------------------------------------------------------
# 保证金
# ---------------------------------------------------------------------------

def held_amount(buyer, topic=None):
    qs = AuctionHold.objects.filter(
        buyer=buyer, status=AuctionHold.Status.HELD)
    if topic is not None:
        qs = qs.filter(topic=topic)
    return _money(qs.aggregate(v=Sum('amount'))['v'] or 0)


def available_balance(buyer):
    return _money(Decimal(buyer.deposit_balance or 0) - held_amount(buyer))


@transaction.atomic
def adjust_deposit(buyer, amount, *, operator=None):
    """保证金充值/提取：正数入金，负数提现（不得超过可用余额）。"""
    _ensure_enabled()
    buyer = Buyer.objects.select_for_update().get(pk=buyer.pk)
    amount = _money(amount)
    if amount == 0:
        raise ValueError('调整金额不能为 0')
    balance = _money(Decimal(buyer.deposit_balance or 0) + amount)
    if balance < 0:
        raise ValueError('保证金余额不足')
    if amount < 0 and balance < held_amount(buyer):
        raise ValueError('提取后余额小于冻结保证金')
    buyer.deposit_balance = balance
    buyer.save(update_fields=['deposit_balance'])
    return buyer


def _freeze_deposit(topic, buyer):
    """首笔出价冻结保证金；同一场次重复出价不重复冻结。"""
    deposit = _money(topic.deposit)
    if deposit <= 0:
        return None
    hold = AuctionHold.objects.select_for_update().filter(
        topic=topic, buyer=buyer).first()
    if hold is not None and hold.status == AuctionHold.Status.HELD:
        return hold
    buyer = Buyer.objects.select_for_update().get(pk=buyer.pk)
    if _money(buyer.deposit_balance) < deposit:
        raise ValueError(
            f'保证金余额不足：需冻结 {deposit}，当前余额 {buyer.deposit_balance}')
    buyer.deposit_balance = _money(buyer.deposit_balance - deposit)
    buyer.save(update_fields=['deposit_balance'])
    if hold is None:
        return AuctionHold.objects.create(
            topic=topic, buyer=buyer, amount=deposit,
            status=AuctionHold.Status.HELD,
        )
    hold.amount = deposit
    hold.status = AuctionHold.Status.HELD
    hold.released_at = None
    hold.save(update_fields=['amount', 'status', 'released_at'])
    return hold


def _release_hold(hold, *, forfeit=False):
    hold = AuctionHold.objects.select_for_update().get(pk=hold.pk)
    if hold.status != AuctionHold.Status.HELD:
        return hold
    if not forfeit:
        buyer = Buyer.objects.select_for_update().get(pk=hold.buyer_id)
        buyer.deposit_balance = _money(buyer.deposit_balance + hold.amount)
        buyer.save(update_fields=['deposit_balance'])
    hold.status = (
        AuctionHold.Status.FORFEITED if forfeit else AuctionHold.Status.RELEASED)
    hold.released_at = timezone.now()
    hold.save(update_fields=['status', 'released_at'])
    return hold


def _settle_holds(topic, winner=None):
    """结标/取消时处理场次冻结：中标没收，其余释放。"""
    for hold in AuctionHold.objects.select_for_update().filter(
            topic=topic, status=AuctionHold.Status.HELD).select_related('buyer'):
        _release_hold(
            hold, forfeit=winner is not None and hold.buyer_id == winner.pk)


@transaction.atomic
def place_bid(offer, buyer, amount, *, note='', operator=None):
    _ensure_enabled()
    offer = AuctionOffer.objects.select_for_update().get(pk=offer.pk)
    topic = AuctionTopic.objects.select_for_update().get(pk=offer.topic_id)
    _ensure_open(topic)
    if offer.status != AuctionOffer.Status.OPEN:
        raise ValueError('拍品已结束')
    if buyer is None or not buyer.is_active:
        raise ValueError('买方不可用')
    amount = Decimal(amount or 0)
    if amount <= 0:
        raise ValueError('出价必须大于 0')
    if amount < offer.start_price:
        raise ValueError(f'出价不得低于起拍价 {offer.start_price}')
    _freeze_deposit(topic, buyer)

    is_sealed = topic.auction_type == AuctionTopic.AuctionType.SEALED
    if is_sealed:
        if _has_bid(offer, buyer):
            raise ValueError('密封报价每家仅可出价一次')
        bid = Bid.objects.create(
            offer=offer, buyer=buyer, amount=amount, is_sealed=True,
            note=note, created_by=operator,
        )
        current_max = offer.bids.filter(is_sealed=True).exclude(
            pk=bid.pk).aggregate(v=Max('amount'))['v']
        if current_max is None or amount > current_max:
            offer.current_price = amount
            offer.save(update_fields=['current_price'])
        return bid

    if topic.auction_type == AuctionTopic.AuctionType.DUTCH:
        if amount != offer.current_price:
            raise ValueError(f'荷兰式拍卖须按当前价 {offer.current_price} 出价')
        bid = Bid.objects.create(
            offer=offer, buyer=buyer, amount=amount, note=note, created_by=operator,
        )
        offer.bids.exclude(pk=bid.pk).filter(status=Bid.Status.ACTIVE).update(
            status=Bid.Status.LOST)
        bid.status = Bid.Status.WON
        bid.save(update_fields=['status'])
        offer.status = AuctionOffer.Status.SOLD
        offer.save(update_fields=['status'])
        _settle(topic, offer, buyer, amount)
        return bid

    # 英式：必须高于当前最高价
    highest = offer.bids.exclude(status=Bid.Status.CANCELLED).aggregate(
        v=Max('amount'))['v']
    min_amount = (highest + topic.min_increment) if highest is not None else offer.start_price
    if amount < min_amount:
        raise ValueError(f'出价不得低于 {min_amount}')
    previous = offer.bids.filter(status=Bid.Status.ACTIVE)
    previous.update(status=Bid.Status.OUTBID)
    bid = Bid.objects.create(
        offer=offer, buyer=buyer, amount=amount, note=note, created_by=operator,
    )
    offer.current_price = amount
    offer.save(update_fields=['current_price'])
    return bid


@transaction.atomic
def _settle(topic, offer, buyer, amount):
    topic.status = AuctionTopic.Status.CLOSED
    topic.winner = buyer
    topic.winning_amount = amount
    topic.closed_at = timezone.now()
    topic.save(update_fields=[
        'status', 'winner', 'winning_amount', 'closed_at', 'updated_at'])
    _settle_holds(topic, winner=buyer)


@transaction.atomic
def close_topic(topic):
    _ensure_enabled()
    topic = AuctionTopic.objects.select_for_update().get(pk=topic.pk)
    if topic.status == AuctionTopic.Status.CLOSED:
        return topic
    if topic.status != AuctionTopic.Status.ACTIVE:
        raise ValueError('仅进行中场次可以结标')
    for offer in topic.offers.select_for_update():
        if offer.status != AuctionOffer.Status.OPEN:
            continue
        bids = offer.bids.exclude(status=Bid.Status.LOST).order_by('-amount', 'created_at')
        top = bids.first()
        if top is None or (offer.reserve_price and top.amount < offer.reserve_price):
            bids.update(status=Bid.Status.LOST)
            offer.status = AuctionOffer.Status.UNSOLD
            offer.save(update_fields=['status'])
            continue
        bids.exclude(pk=top.pk).update(status=Bid.Status.LOST)
        top.status = Bid.Status.WON
        top.save(update_fields=['status'])
        offer.status = AuctionOffer.Status.SOLD
        offer.save(update_fields=['status'])
        _settle(topic, offer, top.buyer, top.amount)
        return topic
    topic.status = AuctionTopic.Status.CLOSED
    topic.closed_at = timezone.now()
    topic.save(update_fields=['status', 'closed_at', 'updated_at'])
    _settle_holds(topic)
    return topic


@transaction.atomic
def cancel_topic(topic, reason=''):
    _ensure_enabled()
    topic = AuctionTopic.objects.select_for_update().get(pk=topic.pk)
    if topic.status == AuctionTopic.Status.CLOSED:
        raise ValueError('已结束场次不能取消')
    topic.status = AuctionTopic.Status.CANCELLED
    if reason:
        topic.description = (topic.description + '\n取消原因：' + reason)[:2000]
    topic.save(update_fields=['status', 'description', 'updated_at'])
    from workflow.services import cancel_pending_approvals

    cancel_pending_approvals(topic)
    _settle_holds(topic)
    return topic


def topic_stats():
    held = AuctionHold.objects.filter(status=AuctionHold.Status.HELD)
    return {
        'enabled': bool(getattr(settings, 'AUCTION_ENABLED', True)),
        'draft': AuctionTopic.objects.filter(status='draft').count(),
        'active': AuctionTopic.objects.filter(status='active').count(),
        'closed': AuctionTopic.objects.filter(status='closed').count(),
        'bids': Bid.objects.count(),
        'holds': held.count(),
        'held_amount': str(_money(held.aggregate(v=Sum('amount'))['v'] or 0)),
    }
