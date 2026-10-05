"""应付服务层：采购收货计提应付 + 付款登记（D9）。

调用方：purchase.services.receive_order 在收货事务内调用 accrue_payable。
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.services import next_number

from .models import Payable, PayablePayment


@transaction.atomic
def accrue_payable(purchase_order, amount, operator=None):
    """采购收货计提应付：首收创建（D20 取号、按账期算到期日），续收累加金额。"""
    if amount is None or amount <= 0:
        raise ValueError('计提金额必须为正数')

    payable = Payable.objects.select_for_update().filter(purchase_order=purchase_order).first()
    if payable is None:
        credit_days = purchase_order.partner.credit_days or 0
        payable = Payable.objects.create(
            code=next_number('payable'),
            partner=purchase_order.partner,
            purchase_order=purchase_order,
            amount=0,
            due_date=purchase_order.order_date + timedelta(days=credit_days),
            note=f'采购收货计提 {purchase_order.code}',
        )
    payable.amount += amount
    payable.save(update_fields=['amount', 'updated_at'])
    payable.refresh_status()
    return payable


@transaction.atomic
def register_payment(payable, amount, *, operator=None, method='bank', paid_at=None, note=''):
    """付款登记：金额不得超过未付金额，登记后刷新状态。"""
    if amount is None or amount <= 0:
        raise ValueError('付款金额必须为正数')
    payable = Payable.objects.select_for_update().get(pk=payable.pk)
    if amount > payable.outstanding:
        raise ValueError(f'付款金额超出未付金额（未付 {payable.outstanding}，本次 {amount}）')
    payment = PayablePayment.objects.create(
        payable=payable, amount=amount, method=method or 'bank',
        paid_at=paid_at or timezone.localdate(), operator=operator, note=note or '',
    )
    payable.paid_amount += amount
    payable.save(update_fields=['paid_amount', 'updated_at'])
    payable.refresh_status()
    return payment
