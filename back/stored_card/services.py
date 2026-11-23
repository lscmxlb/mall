import base64
import hashlib
import secrets
import string
from datetime import timedelta
from decimal import Decimal

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import (
    BatchStatus,
    CardSource,
    CardStatus,
    MemberCard,
    MemberCardBatch,
    StoredCard,
    StoredCardBatch,
    StoredCardFace,
    StoredCardReward,
)

KEY_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
DEFAULT_EXPIRE_DAYS = 360
MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY)


def _fernet():
    raw = getattr(settings, 'STORED_CARD_ENCRYPTION_KEY', '') or settings.SECRET_KEY
    digest = hashlib.sha256(str(raw).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_key(key):
    return _fernet().encrypt(key.encode()).decode()


def decrypt_key(cipher_text):
    try:
        return _fernet().decrypt(cipher_text.encode()).decode()
    except (InvalidToken, ValueError):
        return ''


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()


def _luhn_check_digit(number):
    total = 0
    for index, char in enumerate(reversed(number)):
        digit = int(char)
        if index % 2 == 0:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return str((10 - total % 10) % 10)


def generate_card_no(prefix='88'):
    while True:
        body = ''.join(secrets.choice(string.digits) for _ in range(14))
        card_no = f'{prefix}{body}'
        card_no += _luhn_check_digit(card_no)
        if not StoredCard.objects.filter(card_no=card_no).exists():
            return card_no


def generate_key(length=12):
    return ''.join(secrets.choice(KEY_ALPHABET) for _ in range(length))


def generate_batch_no():
    today = timezone.localdate().strftime('%Y%m%d')
    while True:
        candidate = f'SC{today}{secrets.randbelow(10000):04d}'
        if not StoredCardBatch.objects.filter(batch_no=candidate).exists():
            return candidate


def generate_member_card_number():
    while True:
        candidate = ''.join(secrets.choice(string.digits) for _ in range(12))
        if not MemberCard.objects.filter(card_number=candidate).exists():
            return candidate


def generate_member_password(length=12):
    return ''.join(secrets.choice(KEY_ALPHABET) for _ in range(length))


@transaction.atomic
def create_batch(
    face, total, *, owner=None, owner_name='', owner_level_id=0,
    division_uid=0, reward_ratio=None, operator=None, batch_no='',
):
    total = int(total)
    if total <= 0 or total > 10000:
        raise ValueError('制卡数量需在 1-10000 之间')
    if face.status != 1:
        raise ValueError('面额档已停用')
    batch = StoredCardBatch.objects.create(
        batch_no=batch_no or generate_batch_no(),
        face=face,
        face_value=face.face_value,
        total=total,
        owner=owner,
        owner_level_id=owner_level_id,
        owner_name=owner_name or (getattr(owner, 'username', '') if owner else ''),
        division_uid=division_uid,
        reward_ratio=face.reward_ratio if reward_ratio is None else reward_ratio,
        operator=operator,
    )
    cards = []
    issued = []
    for _ in range(total):
        key = generate_key()
        card_no = generate_card_no()
        issued.append({'card_no': card_no, 'key': key})
        cards.append(StoredCard(
            card_no=card_no,
            key_hash=hash_key(key),
            key_cipher=encrypt_key(key),
            key_mask=f'****{key[-4:]}',
            source=CardSource.OFFLINE,
            batch=batch,
            face=face,
            face_value=batch.face_value,
            status=CardStatus.PENDING,
        ))
    StoredCard.objects.bulk_create(cards)
    return batch, issued


@transaction.atomic
def enable_batch(batch, *, operator=None, expire_days=DEFAULT_EXPIRE_DAYS):
    batch = StoredCardBatch.objects.select_for_update().select_related('face').get(pk=batch.pk)
    if batch.enabled_status == BatchStatus.VOID:
        raise ValueError('批次已作废')
    if batch.enabled_status == BatchStatus.ENABLED:
        return batch
    face = batch.face
    if face.status != 1:
        raise ValueError('面额档已停用')
    now = timezone.now()
    batch.enabled_status = BatchStatus.ENABLED
    batch.enable_time = now
    batch.expire_time = now + timedelta(days=expire_days)
    if operator is not None:
        batch.operator = operator
    batch.save(update_fields=['enabled_status', 'enable_time', 'expire_time', 'operator', 'updated_at'])
    batch.cards.filter(status=CardStatus.PENDING).update(expire_time=batch.expire_time)
    return batch


@transaction.atomic
def void_batch(batch, *, operator=None, remark=''):
    batch = StoredCardBatch.objects.select_for_update().get(pk=batch.pk)
    if batch.enabled_status == BatchStatus.VOID:
        return batch
    batch.enabled_status = BatchStatus.VOID
    if operator is not None:
        batch.operator = operator
    batch.save()
    batch.cards.filter(status__in=[CardStatus.PENDING, CardStatus.REFUNDING]).update(
        status=CardStatus.VOID, remark=remark or '批次作废',
    )
    return batch


def issue_online_card(face, pay_order_id, pay_user, *, count=1, expire_days=DEFAULT_EXPIRE_DAYS, now=None):
    if not pay_order_id:
        raise ValueError('线上购卡必须提供支付订单ID')
    if int(count) != 1:
        raise ValueError('单个支付订单仅发一张卡')
    existing = StoredCard.objects.filter(pay_order_id=pay_order_id).first()
    if existing:
        return existing, False
    if face.status != 1:
        raise ValueError('面额档已停用')
    now = now or timezone.now()
    try:
        with transaction.atomic():
            card = StoredCard.objects.create(
                card_no=generate_card_no(),
                source=CardSource.ONLINE,
                face=face,
                face_value=face.face_value,
                pay_order_id=pay_order_id,
                pay_user=pay_user,
                status=CardStatus.PENDING,
                expire_time=now + timedelta(days=expire_days),
            )
        return card, True
    except IntegrityError:
        return StoredCard.objects.get(pay_order_id=pay_order_id), False


def _find_card(card_no='', key=''):
    if card_no:
        return StoredCard.objects.filter(card_no=str(card_no).strip())
    if key:
        return StoredCard.objects.filter(key_hash=hash_key(str(key).strip()))
    raise ValueError('卡号或卡密必填')


@transaction.atomic
def redeem_card(*, card_no='', key='', user, now=None):
    now = now or timezone.now()
    card = _find_card(card_no, key).select_for_update().select_related('batch', 'face').first()
    if not card:
        raise ValueError('卡号或卡密不存在')
    if card.status == CardStatus.REDEEMED:
        if card.redeem_user_id == getattr(user, 'pk', None):
            return card, getattr(card, 'reward', None), False
        raise ValueError('该卡已被其他用户核销')
    if card.status == CardStatus.REFUNDING:
        raise ValueError('该卡退款处理中')
    if card.status == CardStatus.VOID:
        raise ValueError('该卡已作废')
    if card.status == CardStatus.EXPIRED:
        raise ValueError('该卡已过期')
    if card.expire_time and card.expire_time <= now:
        card.status = CardStatus.EXPIRED
        card.save(update_fields=['status', 'updated_at'])
        raise ValueError('该卡已过期')

    card.status = CardStatus.REDEEMED
    card.redeem_user = user
    card.redeem_time = now
    card.save(update_fields=['status', 'redeem_user', 'redeem_time', 'updated_at'])

    reward = None
    if card.source == CardSource.OFFLINE and card.batch_id:
        batch = card.batch
        ratio = batch.reward_ratio or Decimal('0')
        amount = (card.face_value * ratio / Decimal('100')).quantize(Decimal('0.01'))
        reward, created = StoredCardReward.objects.get_or_create(
            card=card,
            defaults={
                'card_no': card.card_no,
                'batch': batch,
                'owner': batch.owner,
                'owner_level_id': batch.owner_level_id,
                'owner_name': batch.owner_name,
                'division_uid': batch.division_uid,
                'face_value': card.face_value,
                'reward_ratio': ratio,
                'reward_amount': amount,
                'customer': user,
            },
        )
        if not created:
            reward = None
    return card, reward, True


@transaction.atomic
def mark_refunding(card, *, remark=''):
    card = StoredCard.objects.select_for_update().get(pk=card.pk)
    if card.status == CardStatus.REDEEMED:
        raise ValueError('已核销的卡不能发起退款')
    if card.status != CardStatus.PENDING:
        return card
    card.status = CardStatus.REFUNDING
    card.remark = remark
    card.save(update_fields=['status', 'remark', 'updated_at'])
    return card


@transaction.atomic
def void_card(card, *, remark=''):
    card = StoredCard.objects.select_for_update().get(pk=card.pk)
    if card.status == CardStatus.REDEEMED:
        raise ValueError('已核销的卡不能作废')
    card.status = CardStatus.VOID
    card.remark = remark
    card.save(update_fields=['status', 'remark', 'updated_at'])
    return card


def expire_cards(now=None):
    now = now or timezone.now()
    return StoredCard.objects.filter(
        status=CardStatus.PENDING, expire_time__isnull=False, expire_time__lte=now,
    ).update(status=CardStatus.EXPIRED, updated_at=now)


def card_summary(user=None):
    qs = StoredCard.objects.all()
    if user is not None:
        qs = qs.filter(Q(pay_user=user) | Q(redeem_user=user))
    rows = qs.values('status').annotate(count=Count('id'))
    by_status = {CardStatus(row['status']).label: row['count'] for row in rows}
    totals = qs.aggregate(
        total_value=Sum('face_value'),
        redeemed_value=Sum('face_value', filter=Q(status=CardStatus.REDEEMED)),
    )
    return {
        'total': qs.count(),
        'by_status': by_status,
        'total_value': str(_money(totals['total_value'] or 0)),
        'redeemed_value': str(_money(totals['redeemed_value'] or 0)),
    }


@transaction.atomic
def create_member_batch(
    title, total, *, use_start_time=None, use_end_time=None, use_day=0,
    status=0, sort=0, qrcode='', remark='',
):
    total = int(total)
    if total <= 0 or total > 10000:
        raise ValueError('生成数量需在 1-10000 之间')
    batch = MemberCardBatch.objects.create(
        title=title,
        total_num=total,
        use_start_time=use_start_time,
        use_end_time=use_end_time,
        use_day=use_day or 0,
        status=status,
        sort=sort,
        qrcode=qrcode,
        remark=remark,
    )
    cards = []
    passwords = []
    for _ in range(total):
        password = generate_member_password()
        passwords.append(password)
        cards.append(MemberCard(
            batch=batch,
            card_number=generate_member_card_number(),
            password_hash=make_password(password),
            password_mask=f'****{password[-4:]}',
        ))
    MemberCard.objects.bulk_create(cards)
    return batch, passwords


@transaction.atomic
def redeem_member_card(card_number, password, user, *, now=None):
    now = now or timezone.now()
    card = MemberCard.objects.select_for_update().select_related('batch').filter(
        card_number=str(card_number).strip(),
    ).first()
    if not card:
        raise ValueError('会员卡不存在')
    batch = card.batch
    if batch.status != 1:
        raise ValueError('该会员卡批次未生效')
    if batch.use_start_time and now < batch.use_start_time:
        raise ValueError('会员卡尚未到使用时间')
    if batch.use_end_time and now > batch.use_end_time:
        raise ValueError('会员卡已过期')
    if card.status == 1:
        if card.use_user_id == getattr(user, 'pk', None):
            return card, False
        raise ValueError('该会员卡已被使用')
    if not check_password(str(password).strip(), card.password_hash):
        raise ValueError('卡号或密码错误')
    card.status = 1
    card.use_user = user
    card.use_time = now
    card.save(update_fields=['status', 'use_user', 'use_time', 'updated_at'])
    MemberCardBatch.objects.filter(pk=batch.pk).update(used_num=batch.used_num + 1)
    return card, True