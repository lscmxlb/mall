"""专款基金占用（spec §5.8）：付款占用基金余额，冲销释放。"""
from decimal import Decimal

from django.db import transaction

from .models import Fund, FundUsage, Payment


@transaction.atomic
def use_fund_for_payment(payment, operator=None):
    """付款完成时校验基金限制并占用额度；不满足限制抛 ValueError。"""
    if not payment.fund_id:
        return None
    fund = Fund.objects.select_for_update().get(pk=payment.fund_id)
    if fund.status != Fund.Status.ACTIVE:
        raise ValueError(f'专款基金 {fund.code} 已关闭')
    if payment.direction != Payment.Direction.PAY:
        raise ValueError('专款基金只能用于付款')
    if fund.currency_id != payment.currency_id:
        raise ValueError('付款币种与基金币种不一致')
    usage_date = payment.doc_date
    if fund.date_from and usage_date < fund.date_from:
        raise ValueError(f'付款日期早于基金启用日期 {fund.date_from}')
    if fund.date_to and usage_date > fund.date_to:
        raise ValueError(f'付款日期晚于基金截止日期 {fund.date_to}')
    if fund.partner_id and payment.partner_id != fund.partner_id:
        raise ValueError('付款往来单位与基金限定不一致')
    if fund.org_id and payment.org_id and payment.org_id != fund.org_id:
        raise ValueError('付款组织与基金限定组织不一致')
    remaining = fund.remaining
    if payment.amount > remaining:
        raise ValueError(
            f'基金 {fund.code} 剩余 {remaining:.2f}，本次付款 {payment.amount:.2f} 超出额度',
        )

    usage, created = FundUsage.objects.get_or_create(
        payment=payment,
        defaults={
            'fund': fund,
            'doc_no': payment.doc_no,
            'amount': payment.amount,
            'usage_date': usage_date,
            'note': payment.note or '',
            'created_by': operator,
        },
    )
    if not created:
        return usage
    fund.used_amount += payment.amount
    fund.save(update_fields=['used_amount', 'updated_at'])
    return usage


@transaction.atomic
def release_fund_for_payment(payment):
    """付款冲销：删除占用并回退基金余额。"""
    usage = FundUsage.objects.select_for_update().filter(payment=payment).first()
    if usage is None:
        return None
    fund = Fund.objects.select_for_update().get(pk=usage.fund_id)
    fund.used_amount = max(Decimal('0'), fund.used_amount - usage.amount)
    fund.save(update_fields=['used_amount', 'updated_at'])
    usage.delete()
    return fund
