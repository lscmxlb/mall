"""入驻商档案服务层（D8）：D20 取号 + 状态机落态。"""
from django.utils import timezone

from core.services import next_number

from .models import Merchant


class MerchantError(Exception):
    """入驻商操作非法（状态机/校验）。"""


def create_merchant(*, name, **fields):
    """创建入驻商：自动取号（D20 merchant 规则），初始状态 pending。"""
    if not name:
        raise MerchantError('入驻商名称不能为空')
    code = fields.pop('code', None) or next_number('merchant')
    return Merchant.objects.create(code=code, name=name, status='pending', **fields)


def update_merchant(merchant, **fields):
    """档案编辑：code 不可改；其余字段直写。"""
    fields.pop('code', None)
    for attr, value in fields.items():
        setattr(merchant, attr, value)
    merchant.save()
    return merchant


def approve_merchant(merchant, *, user=None, comment=''):
    """审核通过：仅 pending → approved。"""
    if merchant.status != 'pending':
        raise MerchantError(f'仅待审核状态可审核通过（当前：{merchant.get_status_display()}）')
    merchant.status = 'approved'
    merchant.approved_at = timezone.now()
    if user is not None and user.is_authenticated:
        merchant.approved_by = user
    if comment:
        merchant.review_comment = comment
    merchant.save()
    return merchant


def reject_merchant(merchant, *, user=None, comment=''):
    """驳回：仅 pending → rejected。"""
    if merchant.status != 'pending':
        raise MerchantError(f'仅待审核状态可驳回（当前：{merchant.get_status_display()}）')
    merchant.status = 'rejected'
    if user is not None and user.is_authenticated:
        merchant.approved_by = user
    if comment:
        merchant.review_comment = comment
    merchant.save()
    return merchant


def suspend_merchant(merchant, *, user=None, comment=''):
    """停用：仅 approved → suspended。"""
    if merchant.status != 'approved':
        raise MerchantError(f'仅已通过状态可停用（当前：{merchant.get_status_display()}）')
    merchant.status = 'suspended'
    if comment:
        merchant.review_comment = comment
    merchant.save()
    return merchant


def resume_merchant(merchant, *, user=None, comment=''):
    """恢复：仅 suspended → approved。"""
    if merchant.status != 'suspended':
        raise MerchantError(f'仅已停用状态可恢复（当前：{merchant.get_status_display()}）')
    merchant.status = 'approved'
    if comment:
        merchant.review_comment = comment
    merchant.save()
    return merchant


def assign_listing_merchant(products, merchant):
    """批量分配商品归属：写入各商品的商城 listing.merchant（单一来源）。

    merchant=None 表示改回自营。同步在库商品与未派生 listing 的商品。
    """
    from listings.services import ensure_mall_listing

    changed = 0
    for product in products:
        listing = ensure_mall_listing(product)
        if listing.merchant_id != (merchant.pk if merchant else None):
            listing.merchant = merchant
            listing.save(update_fields=['merchant', 'updated_at'])
            changed += 1
    return changed


def delete_merchant(merchant):
    """删除入驻商：存在关联订单（含退款）或结算记录时禁删，改用停用。

    Order/Refund/Settlement 均为 CASCADE，直接删除会连带清掉交易与结算记录。
    """
    from orders.models import Order
    from settlement.models import Settlement, SettlementEntry

    if Order.objects.filter(merchant=merchant).exists():
        raise MerchantError('该入驻商存在关联订单，不可删除；如需停止经营请改为「停用」')
    if Settlement.objects.filter(merchant=merchant).exists():
        raise MerchantError('该入驻商存在结算单，不可删除；如需停止经营请改为「停用」')
    if SettlementEntry.objects.filter(merchant=merchant).exists():
        raise MerchantError('该入驻商存在结算台账，不可删除；如需停止经营请改为「停用」')
    merchant.delete()
