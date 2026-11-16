"""M3-7 订阅服务：订阅类型 → 起租 → 周期计费开票 → 暂停/恢复/取消/到期。

复用了销售发票（`accounting.Invoice` direction=sales）与过账引擎：
每期开票完成即生成应收，和 B2B 销售链同一口径。与 `tenants.Subscription`
（SaaS 租户订阅，控制平面）是两套独立数据，互不读写。
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from accounting.models import Invoice, InvoiceLine
from accounting.services import default_schema
from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.models import Currency
from roles.data_scope import scope_kwargs

from .models import Subscription, SubscriptionBilling, SubscriptionType

MONEY = Decimal('0.01')
RATE = Decimal('0.0001')
CUSTOMER_TYPES = ('customer', 'both')
MAX_BILLING_CATCH_UP = 60


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _rate(value):
    return Decimal(value or 0).quantize(RATE, rounding=ROUND_HALF_UP)


def _default_currency():
    currency = Currency.objects.filter(is_base=True, is_active=True).first()
    if currency is None:
        currency = Currency.objects.filter(is_active=True).order_by('id').first()
    if currency is None:
        raise ValueError('未配置币种，请先维护币种主数据')
    return currency


def _add_period(start, unit, count):
    """按天/周/月/年推进日期；月末不足时钳到当月最后一天（1/31 + 1 月 = 2/28）。"""
    if unit == SubscriptionType.PeriodUnit.DAY:
        return start + timedelta(days=count)
    if unit == SubscriptionType.PeriodUnit.WEEK:
        return start + timedelta(weeks=count)
    if unit == SubscriptionType.PeriodUnit.MONTH:
        month_index = start.month - 1 + count
        year = start.year + month_index // 12
        month = month_index % 12 + 1
    else:
        year, month = start.year + count, start.month
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _validate_type(*, name, price, tax_rate, period_count):
    if not (name or '').strip():
        raise ValueError('订阅类型名称不能为空')
    price = _money(price)
    if price < 0:
        raise ValueError('订阅单价不能为负')
    tax_rate = _rate(tax_rate)
    if tax_rate < 0 or tax_rate >= 1:
        raise ValueError('税率必须在 [0, 1) 之间')
    if period_count is None or int(period_count) <= 0:
        raise ValueError('周期数必须大于 0')
    return price, tax_rate, int(period_count)


# ---------------------------------------------------------------------------
# 订阅类型
# ---------------------------------------------------------------------------

@transaction.atomic
def create_type(*, name, product, period_unit=SubscriptionType.PeriodUnit.MONTH,
                period_count=1, price=0, tax_rate=0, auto_renew=True,
                is_active=True, note='', operator=None):
    price, tax_rate, period_count = _validate_type(
        name=name, price=price, tax_rate=tax_rate, period_count=period_count,
    )
    if period_unit not in SubscriptionType.PeriodUnit.values:
        raise ValueError('周期单位不正确')
    if SubscriptionType.objects.filter(name=name.strip()).exists():
        raise ValueError('订阅类型名称已存在')
    return SubscriptionType.objects.create(
        name=name.strip(), product=product, period_unit=period_unit,
        period_count=period_count, price=price, tax_rate=tax_rate,
        auto_renew=auto_renew, is_active=is_active, note=note, created_by=operator,
    )


@transaction.atomic
def update_type(subscription_type, **fields):
    data = {
        'product': subscription_type.product,
        'period_unit': subscription_type.period_unit,
        'price': subscription_type.price,
        'tax_rate': subscription_type.tax_rate,
        'period_count': subscription_type.period_count,
        'name': subscription_type.name,
    }
    data.update(fields)
    price, tax_rate, period_count = _validate_type(
        name=data['name'], price=data['price'], tax_rate=data['tax_rate'],
        period_count=data['period_count'],
    )
    if data['period_unit'] not in SubscriptionType.PeriodUnit.values:
        raise ValueError('周期单位不正确')
    name = data['name'].strip()
    if SubscriptionType.objects.filter(name=name).exclude(pk=subscription_type.pk).exists():
        raise ValueError('订阅类型名称已存在')

    for field in (
        'product', 'period_unit', 'price', 'tax_rate', 'period_count',
        'auto_renew', 'is_active', 'note',
    ):
        if field in fields:
            setattr(subscription_type, field, fields[field])
    subscription_type.name = name
    subscription_type.price = price
    subscription_type.tax_rate = tax_rate
    subscription_type.period_count = period_count
    subscription_type.save()
    return subscription_type


@transaction.atomic
def delete_type(subscription_type):
    if Subscription.objects.filter(subscription_type=subscription_type).exists():
        raise ValueError('订阅类型已被订阅引用，不能删除，请改为停用')
    subscription_type.delete()


# ---------------------------------------------------------------------------
# 订阅
# ---------------------------------------------------------------------------

def _validate_subscription(*, partner, subscription_type, start_date, quantity, end_date):
    if partner is None:
        raise ValueError('客户不能为空')
    if partner.type not in CUSTOMER_TYPES:
        raise ValueError('所选往来单位不是客户/既供又客类型')
    if not partner.is_active:
        raise ValueError('客户已停用，不能订阅')
    if subscription_type is None:
        raise ValueError('订阅类型不能为空')
    if not subscription_type.is_active:
        raise ValueError('订阅类型已停用，不能起租')
    if start_date is None:
        raise ValueError('起租日期不能为空')
    quantity = Decimal(quantity or 0)
    if quantity <= 0:
        raise ValueError('订阅数量必须大于 0')
    if end_date and end_date < start_date:
        raise ValueError('结束日期不能早于起租日期')


@transaction.atomic
def create_subscription(*, partner, subscription_type, start_date, quantity=1,
                        end_date=None, auto_renew=None, currency=None,
                        note='', operator=None):
    _validate_subscription(
        partner=partner, subscription_type=subscription_type, start_date=start_date,
        quantity=quantity, end_date=end_date,
    )
    return Subscription.objects.create(
        partner=partner, subscription_type=subscription_type,
        start_date=start_date, next_billing_date=start_date, end_date=end_date,
        quantity=Decimal(quantity or 1), price=subscription_type.price,
        tax_rate=subscription_type.tax_rate,
        currency=currency or _default_currency(),
        auto_renew=subscription_type.auto_renew if auto_renew is None else auto_renew,
        note=note, created_by=operator,
        **scope_kwargs(Subscription, operator),
    )


@transaction.atomic
def update_subscription(subscription, **fields):
    allowed = ('quantity', 'end_date', 'auto_renew', 'note')
    unknown = set(fields) - set(allowed)
    if unknown:
        raise ValueError(f'不允许修改字段：{sorted(unknown)}')
    if subscription.status in (Subscription.Status.CANCELLED, Subscription.Status.EXPIRED):
        raise ValueError(f'当前状态（{subscription.get_status_display()}）不能修改')
    if 'quantity' in fields:
        quantity = Decimal(fields['quantity'] or 0)
        if quantity <= 0:
            raise ValueError('订阅数量必须大于 0')
        subscription.quantity = quantity
    if 'end_date' in fields:
        end_date = fields['end_date']
        if end_date and end_date < subscription.start_date:
            raise ValueError('结束日期不能早于起租日期')
        if end_date and end_date < subscription.next_billing_date:
            raise ValueError('结束日期不能早于下次计费日期')
        subscription.end_date = end_date
    if 'auto_renew' in fields:
        subscription.auto_renew = bool(fields['auto_renew'])
    if 'note' in fields:
        subscription.note = fields['note']
    subscription.save()
    return subscription


@transaction.atomic
def pause_subscription(subscription):
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != Subscription.Status.ACTIVE:
        raise ValueError(f'当前状态（{subscription.get_status_display()}）不能暂停')
    subscription.status = Subscription.Status.PAUSED
    subscription.save(update_fields=['status', 'updated_at'])
    return subscription


@transaction.atomic
def resume_subscription(subscription):
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != Subscription.Status.PAUSED:
        raise ValueError(f'当前状态（{subscription.get_status_display()}）不能恢复')
    if subscription.end_date and subscription.end_date < timezone.localdate():
        subscription.status = Subscription.Status.EXPIRED
        subscription.save(update_fields=['status', 'updated_at'])
        raise ValueError('订阅已过结束日期，不能恢复')
    subscription.status = Subscription.Status.ACTIVE
    subscription.save(update_fields=['status', 'updated_at'])
    return subscription


@transaction.atomic
def cancel_subscription(subscription):
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status not in (Subscription.Status.ACTIVE, Subscription.Status.PAUSED):
        raise ValueError(f'当前状态（{subscription.get_status_display()}）不能取消')
    subscription.status = Subscription.Status.CANCELLED
    subscription.cancelled_at = timezone.now()
    subscription.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    return subscription


@transaction.atomic
def delete_subscription(subscription):
    if subscription.billings.exists():
        raise ValueError('订阅已有计费记录，不能删除，请改为取消')
    subscription.delete()


# ---------------------------------------------------------------------------
# 计费（开票）
# ---------------------------------------------------------------------------

def _next_period(subscription):
    period_start = subscription.next_billing_date
    next_start = _add_period(
        period_start,
        subscription.subscription_type.period_unit,
        subscription.subscription_type.period_count,
    )
    return period_start, next_start - timedelta(days=1), next_start


@transaction.atomic
def bill_subscription(subscription, *, doc_date=None, operator=None):
    """为当前计费周期生成销售发票（完成即生成应收），并推进下次计费日。"""
    subscription = (
        Subscription.objects.select_for_update()
        .select_related('subscription_type__product', 'partner', 'currency')
        .get(pk=subscription.pk)
    )
    if subscription.status != Subscription.Status.ACTIVE:
        raise ValueError(f'当前状态（{subscription.get_status_display()}）不能计费')
    period_start, period_end, next_start = _next_period(subscription)
    if subscription.end_date and period_start > subscription.end_date:
        raise ValueError('订阅已到结束日期，不能继续计费')
    if subscription.billings.filter(period_start=period_start).exists():
        raise ValueError(f'{period_start} 周期已生成计费记录')

    amount = subscription.period_amount
    tax_amount = (amount * subscription.tax_rate).quantize(MONEY, rounding=ROUND_HALF_UP)
    total_amount = amount + tax_amount
    seq = subscription.billings.count() + 1
    billing = SubscriptionBilling.objects.create(
        subscription=subscription, seq=seq,
        period_start=period_start, period_end=period_end,
        due_date=doc_date or timezone.localdate(),
        amount=amount, tax_amount=tax_amount, total_amount=total_amount,
    )

    invoice = Invoice.objects.create(
        doc_no=_next_invoice_no(),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date or timezone.localdate(),
        schema=default_schema(),
        currency=subscription.currency,
        conversion_rate=1,
        partner=subscription.partner,
        description=f'订阅 {subscription.code} {period_start}~{period_end}',
        created_by=operator,
        org=subscription.org,
    )
    InvoiceLine.objects.create(
        invoice=invoice, line_no=1,
        product=subscription.subscription_type.product,
        quantity=subscription.quantity,
        unit_price=subscription.price,
        tax_rate=subscription.tax_rate,
        description=(
            f'{subscription.subscription_type.name} '
            f'{period_start}~{period_end}'
        ),
    )
    apply_action(invoice, DocAction.COMPLETE, operator=operator)
    invoice.refresh_from_db()
    if invoice.doc_status != DocStatus.COMPLETED:
        raise ValueError('订阅发票过账失败')

    billing.invoice = invoice
    billing.status = SubscriptionBilling.Status.INVOICED
    billing.invoiced_at = timezone.now()
    billing.save(update_fields=['invoice', 'status', 'invoiced_at'])

    subscription.next_billing_date = next_start
    subscription.last_billed_at = billing.invoiced_at
    if subscription.end_date and next_start > subscription.end_date:
        subscription.status = Subscription.Status.EXPIRED
    subscription.save(update_fields=[
        'next_billing_date', 'last_billed_at', 'status', 'updated_at',
    ])
    return billing


def _next_invoice_no():
    from core.services import next_number
    return next_number('sales_invoice')


def bill_due_subscriptions(*, today=None, operator=None, limit=MAX_BILLING_CATCH_UP):
    """批量补计费：自动续费且已到计费日的订阅逐期开票，单笔失败不影响其他订阅。"""
    today = today or timezone.localdate()
    results = []
    errors = []
    subscriptions = (
        Subscription.objects
        .filter(
            status=Subscription.Status.ACTIVE, auto_renew=True,
            next_billing_date__lte=today,
        )
        .select_related('subscription_type', 'partner')
        .order_by('next_billing_date', 'id')
    )
    for subscription in subscriptions:
        for _ in range(limit):
            subscription.refresh_from_db()
            if not subscription.due_on(today):
                break
            try:
                billing = bill_subscription(subscription, doc_date=today, operator=operator)
            except ValueError as exc:
                errors.append({'subscription': subscription.code, 'error': str(exc)})
                break
            results.append(billing.id)
    return {
        'billed': len(results),
        'billing_ids': results,
        'errors': errors,
    }


def expire_subscriptions(*, today=None):
    """结束日期已过的生效订阅置为已到期（暂停中的不自动到期，保留人工恢复）。"""
    today = today or timezone.localdate()
    return Subscription.objects.filter(
        status=Subscription.Status.ACTIVE, end_date__lt=today,
    ).update(status=Subscription.Status.EXPIRED, updated_at=timezone.now())


def send_due_reminders(*, today=None, days_ahead=7):
    """下次计费日临近的订阅打提醒标记（同一天只提醒一次），返回订阅 ID。"""
    today = today or timezone.localdate()
    until = today + timedelta(days=days_ahead)
    now = timezone.now()
    reminded = []
    subscriptions = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE, auto_renew=True,
        next_billing_date__gte=today, next_billing_date__lte=until,
    ).order_by('next_billing_date', 'id')
    for subscription in subscriptions:
        reminded_on = (
            timezone.localtime(subscription.reminded_at).date()
            if subscription.reminded_at else None
        )
        if reminded_on and reminded_on >= today:
            continue
        subscription.reminded_at = now
        subscription.save(update_fields=['reminded_at', 'updated_at'])
        reminded.append(subscription.id)
    return reminded
