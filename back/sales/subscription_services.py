"""M3-7 订阅服务：SLA → 订阅类型 → 起租 → 周期/交付计费开票 → 暂停/恢复/取消/到期。

复用了销售发票（`accounting.Invoice` direction=sales）与过账引擎：
每期开票完成即生成应收，和 B2B 销售链同一口径。与 `tenants.Subscription`
（SaaS 租户订阅，控制平面）是两套独立数据，互不读写。

M4 补强：交付记录按 SLA 判定响应/解决/可用率，违约赔付在下一次计费时
抵扣（`gross_amount - credit_amount = amount`）；按交付计费的订阅类型
必须先在周期内登记并标记交付，开票时按交付数量计价。
"""
import calendar
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from accounting.models import Invoice, InvoiceLine
from accounting.services import default_schema
from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.models import Currency
from roles.data_scope import scope_kwargs

from .models import (
    ServiceLevelPlan,
    Subscription,
    SubscriptionBilling,
    SubscriptionDelivery,
    SubscriptionType,
)

MONEY = Decimal('0.01')
RATE = Decimal('0.0001')
PERCENT = Decimal('0.01')
UNIT_PRICE = Decimal('0.000001')
CUSTOMER_TYPES = ('customer', 'both')
MAX_BILLING_CATCH_UP = 60


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _rate(value):
    return Decimal(value or 0).quantize(RATE, rounding=ROUND_HALF_UP)


def _percent(value):
    return Decimal(value or 0).quantize(PERCENT, rounding=ROUND_HALF_UP)


def _hours(value):
    return Decimal(value or 0).quantize(PERCENT, rounding=ROUND_HALF_UP)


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


def _day_start(value):
    return timezone.make_aware(datetime.combine(value, time.min))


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
# 服务级别协议（SLA）
# ---------------------------------------------------------------------------

SLA_FIELDS = (
    'name', 'coverage', 'response_hours', 'resolve_hours', 'uptime_percent',
    'credit_percent', 'is_active', 'note',
)


def _validate_sla(*, name, coverage, response_hours, resolve_hours,
                  uptime_percent, credit_percent):
    if not (name or '').strip():
        raise ValueError('SLA 名称不能为空')
    if coverage not in ServiceLevelPlan.Coverage.values:
        raise ValueError('服务时段不正确')
    response_hours = _hours(response_hours)
    resolve_hours = _hours(resolve_hours)
    if response_hours < 0:
        raise ValueError('响应时限不能为负')
    if resolve_hours < 0:
        raise ValueError('解决时限不能为负')
    uptime_percent = _percent(uptime_percent)
    if uptime_percent < 0 or uptime_percent > 100:
        raise ValueError('可用率承诺应在 0~100 之间')
    credit_percent = _percent(credit_percent)
    if credit_percent < 0 or credit_percent > 100:
        raise ValueError('违约赔付比例应在 0~100 之间')
    return {
        'name': name.strip(), 'coverage': coverage,
        'response_hours': response_hours, 'resolve_hours': resolve_hours,
        'uptime_percent': uptime_percent, 'credit_percent': credit_percent,
    }


@transaction.atomic
def create_service_level_plan(*, name, coverage=ServiceLevelPlan.Coverage.BUSINESS,
                              response_hours=0, resolve_hours=0, uptime_percent=0,
                              credit_percent=0, is_active=True, note='', operator=None):
    values = _validate_sla(
        name=name, coverage=coverage, response_hours=response_hours,
        resolve_hours=resolve_hours, uptime_percent=uptime_percent,
        credit_percent=credit_percent,
    )
    if ServiceLevelPlan.objects.filter(name=values['name']).exists():
        raise ValueError('SLA 名称已存在')
    return ServiceLevelPlan.objects.create(
        **values, is_active=is_active, note=note or '', created_by=operator,
    )


@transaction.atomic
def update_service_level_plan(plan, **fields):
    unknown = set(fields) - set(SLA_FIELDS)
    if unknown:
        raise ValueError(f'不允许修改字段：{sorted(unknown)}')
    data = {field: getattr(plan, field) for field in SLA_FIELDS}
    data.update(fields)
    values = _validate_sla(
        name=data['name'], coverage=data['coverage'],
        response_hours=data['response_hours'],
        resolve_hours=data['resolve_hours'],
        uptime_percent=data['uptime_percent'],
        credit_percent=data['credit_percent'],
    )
    if (
        ServiceLevelPlan.objects.filter(name=values['name'])
        .exclude(pk=plan.pk).exists()
    ):
        raise ValueError('SLA 名称已存在')
    for field, value in values.items():
        setattr(plan, field, value)
    for field in ('is_active', 'note'):
        if field in fields:
            setattr(plan, field, fields[field])
    plan.save()
    return plan


@transaction.atomic
def delete_service_level_plan(plan):
    if plan.subscription_types.exists() or plan.subscriptions.exists():
        raise ValueError('服务级别已被订阅类型或订阅引用，不能删除，请改为停用')
    plan.delete()


# ---------------------------------------------------------------------------
# 订阅类型
# ---------------------------------------------------------------------------

@transaction.atomic
def create_type(*, name, product, period_unit=SubscriptionType.PeriodUnit.MONTH,
                period_count=1, price=0, tax_rate=0, auto_renew=True,
                is_active=True, note='', operator=None,
                billing_basis=SubscriptionType.BillingBasis.PERIOD, sla=None):
    price, tax_rate, period_count = _validate_type(
        name=name, price=price, tax_rate=tax_rate, period_count=period_count,
    )
    if period_unit not in SubscriptionType.PeriodUnit.values:
        raise ValueError('周期单位不正确')
    if billing_basis not in SubscriptionType.BillingBasis.values:
        raise ValueError('计费依据不正确')
    if sla is not None and not sla.is_active:
        raise ValueError('所选服务级别已停用')
    if SubscriptionType.objects.filter(name=name.strip()).exists():
        raise ValueError('订阅类型名称已存在')
    return SubscriptionType.objects.create(
        name=name.strip(), product=product, period_unit=period_unit,
        period_count=period_count, price=price, tax_rate=tax_rate,
        auto_renew=auto_renew, is_active=is_active, note=note, created_by=operator,
        billing_basis=billing_basis, sla=sla,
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
        'billing_basis': subscription_type.billing_basis,
    }
    data.update(fields)
    price, tax_rate, period_count = _validate_type(
        name=data['name'], price=data['price'], tax_rate=data['tax_rate'],
        period_count=data['period_count'],
    )
    if data['period_unit'] not in SubscriptionType.PeriodUnit.values:
        raise ValueError('周期单位不正确')
    if data['billing_basis'] not in SubscriptionType.BillingBasis.values:
        raise ValueError('计费依据不正确')
    if data.get('sla') is not None and not data['sla'].is_active:
        raise ValueError('所选服务级别已停用')
    name = data['name'].strip()
    if SubscriptionType.objects.filter(name=name).exclude(pk=subscription_type.pk).exists():
        raise ValueError('订阅类型名称已存在')

    for field in (
        'product', 'period_unit', 'price', 'tax_rate', 'period_count',
        'auto_renew', 'is_active', 'note', 'billing_basis', 'sla',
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
                        note='', operator=None, sla=None):
    _validate_subscription(
        partner=partner, subscription_type=subscription_type, start_date=start_date,
        quantity=quantity, end_date=end_date,
    )
    if sla is not None and not sla.is_active:
        raise ValueError('所选服务级别已停用')
    return Subscription.objects.create(
        partner=partner, subscription_type=subscription_type, sla=sla,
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
    allowed = ('quantity', 'end_date', 'auto_renew', 'note', 'sla')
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
    if 'sla' in fields:
        sla = fields['sla']
        if sla is not None and not sla.is_active:
            raise ValueError('所选服务级别已停用')
        subscription.sla = sla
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
    if subscription.deliveries.exists():
        raise ValueError('订阅已有交付记录，不能删除，请改为取消')
    subscription.delete()


# ---------------------------------------------------------------------------
# 交付记录（SubscriptionDelivery）
# ---------------------------------------------------------------------------

def _ensure_delivery_open(delivery):
    if not delivery.is_open:
        raise ValueError(f'当前交付状态（{delivery.get_status_display()}）不能继续维护')


def _validate_period(period_start, period_end):
    if period_start is None or period_end is None:
        raise ValueError('服务期开始/结束不能为空')
    if period_end < period_start:
        raise ValueError('服务期结束不能早于开始')


@transaction.atomic
def create_delivery(*, subscription, period_start, period_end, description='',
                    quantity=1, downtime_hours=0, sla=None, operator=None):
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != Subscription.Status.ACTIVE:
        raise ValueError(f'当前订阅状态（{subscription.get_status_display()}）不能登记交付')
    _validate_period(period_start, period_end)
    quantity = Decimal(quantity or 0)
    if quantity <= 0:
        raise ValueError('交付数量必须大于 0')
    downtime_hours = _hours(downtime_hours)
    if downtime_hours < 0:
        raise ValueError('中断时长不能为负')
    if sla is not None and not sla.is_active:
        raise ValueError('所选服务级别已停用')
    if sla is None:
        sla = subscription.effective_sla
    seq = (subscription.deliveries.aggregate(max_seq=Max('seq'))['max_seq'] or 0) + 1
    return SubscriptionDelivery.objects.create(
        subscription=subscription, seq=seq,
        period_start=period_start, period_end=period_end,
        description=description or '', quantity=quantity,
        downtime_hours=downtime_hours, sla=sla,
        sla_state=(
            SubscriptionDelivery.SlaState.NONE if sla is None
            else SubscriptionDelivery.SlaState.PENDING
        ),
        created_by=operator,
        **scope_kwargs(SubscriptionDelivery, operator),
    )


@transaction.atomic
def update_delivery(delivery, **fields):
    allowed = ('description', 'quantity', 'period_start', 'period_end', 'sla', 'downtime_hours')
    unknown = set(fields) - set(allowed)
    if unknown:
        raise ValueError(f'不允许修改字段：{sorted(unknown)}')
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    _ensure_delivery_open(delivery)
    if delivery.credit_applied_at:
        raise ValueError('赔付已抵扣，不能修改交付记录')
    if 'period_start' in fields or 'period_end' in fields:
        _validate_period(
            fields.get('period_start', delivery.period_start),
            fields.get('period_end', delivery.period_end),
        )
        if 'period_start' in fields:
            delivery.period_start = fields['period_start']
        if 'period_end' in fields:
            delivery.period_end = fields['period_end']
    if 'quantity' in fields:
        quantity = Decimal(fields['quantity'] or 0)
        if quantity <= 0:
            raise ValueError('交付数量必须大于 0')
        delivery.quantity = quantity
    if 'downtime_hours' in fields:
        downtime = _hours(fields['downtime_hours'])
        if downtime < 0:
            raise ValueError('中断时长不能为负')
        delivery.downtime_hours = downtime
    if 'description' in fields:
        delivery.description = (fields['description'] or '')[:300]
    if 'sla' in fields:
        sla = fields['sla']
        if sla is not None and not sla.is_active:
            raise ValueError('所选服务级别已停用')
        delivery.sla = sla
        delivery.sla_state = (
            SubscriptionDelivery.SlaState.NONE if sla is None
            else SubscriptionDelivery.SlaState.PENDING
        )
        delivery.breach_reason = ''
        delivery.credit_amount = Decimal('0.00')
    delivery.save()
    return delivery


@transaction.atomic
def mark_delivery_delivered(delivery, *, delivered_at=None):
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    if delivery.status != SubscriptionDelivery.Status.PENDING:
        raise ValueError(f'当前交付状态（{delivery.get_status_display()}）不能标记交付')
    delivery.status = SubscriptionDelivery.Status.DELIVERED
    delivery.delivered_at = delivered_at or timezone.now()
    delivery.save(update_fields=['status', 'delivered_at', 'updated_at'])
    return delivery


@transaction.atomic
def respond_delivery(delivery, *, response_at=None):
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    _ensure_delivery_open(delivery)
    if delivery.response_at is None:
        delivery.response_at = response_at or timezone.now()
        delivery.save(update_fields=['response_at', 'updated_at'])
    return delivery


@transaction.atomic
def resolve_delivery(delivery, *, resolved_at=None):
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    _ensure_delivery_open(delivery)
    resolved_at = resolved_at or timezone.now()
    if delivery.resolved_at is None:
        delivery.resolved_at = resolved_at
        if delivery.response_at is None:
            delivery.response_at = resolved_at
        delivery.save(update_fields=['resolved_at', 'response_at', 'updated_at'])
    return delivery


@transaction.atomic
def review_delivery_sla(delivery, *, now=None, operator=None):
    """按 SLA 判定响应/解决/可用率：写入达标状态、违约原因与赔付金额。"""
    delivery = (
        SubscriptionDelivery.objects.select_for_update(of=('self',))
        .select_related('subscription', 'subscription__subscription_type', 'sla')
        .get(pk=delivery.pk)
    )
    if delivery.status == SubscriptionDelivery.Status.CANCELLED:
        raise ValueError('交付已取消，不能判定 SLA')
    if delivery.credit_applied_at:
        raise ValueError('赔付已抵扣，不能重新判定 SLA')

    sla = delivery.sla or delivery.subscription.effective_sla
    now = now or timezone.now()
    if sla is None:
        delivery.sla = None
        delivery.sla_state = SubscriptionDelivery.SlaState.NONE
        delivery.breach_reason = ''
        delivery.credit_amount = Decimal('0.00')
        delivery.save(update_fields=[
            'sla', 'sla_state', 'breach_reason', 'credit_amount', 'updated_at',
        ])
        return delivery

    delivery.sla = sla
    reasons = []
    period_start = _day_start(delivery.period_start)
    if sla.response_hours > 0:
        deadline = period_start + timedelta(hours=float(sla.response_hours))
        actual = delivery.response_at or now
        if actual > deadline:
            reasons.append(f'响应超时（承诺 {sla.response_hours} 小时）')
    if sla.resolve_hours > 0:
        resolve_from = delivery.response_at or period_start
        deadline = resolve_from + timedelta(hours=float(sla.resolve_hours))
        actual = delivery.resolved_at or now
        if actual > deadline:
            reasons.append(f'解决超时（承诺 {sla.resolve_hours} 小时）')
    allowed_downtime = sla.allowed_downtime_hours(
        (delivery.period_end - delivery.period_start).days + 1,
    )
    if allowed_downtime is not None and delivery.downtime_hours > allowed_downtime:
        reasons.append(
            f'中断 {delivery.downtime_hours} 小时，超出允许 {allowed_downtime} 小时'
        )

    delivery.sla_state = (
        SubscriptionDelivery.SlaState.BREACHED if reasons
        else SubscriptionDelivery.SlaState.OK
    )
    delivery.breach_reason = '；'.join(reasons)[:300]
    if reasons and sla.credit_percent > 0:
        credit = delivery.subscription.period_amount * sla.credit_percent / Decimal('100')
        delivery.credit_amount = _money(credit)
    else:
        delivery.credit_amount = Decimal('0.00')
    delivery.save(update_fields=[
        'sla', 'sla_state', 'breach_reason', 'credit_amount', 'updated_at',
    ])
    return delivery


@transaction.atomic
def cancel_delivery(delivery):
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    if delivery.status not in (
        SubscriptionDelivery.Status.PENDING, SubscriptionDelivery.Status.DELIVERED,
    ):
        raise ValueError(f'当前交付状态（{delivery.get_status_display()}）不能取消')
    if delivery.billing_id or delivery.invoice_id:
        raise ValueError('交付已关联计费，不能取消')
    if delivery.sla_state == SubscriptionDelivery.SlaState.BREACHED or delivery.credit_amount > 0:
        raise ValueError('交付已判定违约，不能取消')
    delivery.status = SubscriptionDelivery.Status.CANCELLED
    delivery.save(update_fields=['status', 'updated_at'])
    return delivery


@transaction.atomic
def delete_delivery(delivery):
    delivery = SubscriptionDelivery.objects.select_for_update().get(pk=delivery.pk)
    if delivery.status not in (
        SubscriptionDelivery.Status.PENDING, SubscriptionDelivery.Status.CANCELLED,
    ):
        raise ValueError(f'当前交付状态（{delivery.get_status_display()}）不能删除')
    if delivery.billing_id or delivery.invoice_id:
        raise ValueError('交付已关联计费，不能删除')
    delivery.delete()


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


def _billing_basis(subscription, period_start, period_end):
    """返回 (gross 不含税金额, 开票数量, 本期交付记录)。"""
    if subscription.billing_basis == SubscriptionType.BillingBasis.DELIVERY:
        deliveries = list(
            SubscriptionDelivery.objects.select_for_update().filter(
                subscription=subscription,
                status=SubscriptionDelivery.Status.DELIVERED,
                period_start__lte=period_end,
                period_end__gte=period_start,
            ).order_by('period_start', 'id')
        )
        if not deliveries:
            raise ValueError('按交付计费：本周期没有已交付记录，请先登记并标记交付')
        quantity = sum((row.quantity for row in deliveries), Decimal('0'))
        return _money(subscription.price * quantity), quantity, deliveries
    return subscription.period_amount, subscription.quantity, []


@transaction.atomic
def bill_subscription(subscription, *, doc_date=None, operator=None):
    """为当前计费周期生成销售发票（完成即生成应收），并推进下次计费日。

    - 按周期：金额 = 单价 × 订阅数量；
    - 按交付：金额 = 单价 × 本期已交付数量，开票后交付记录置为已开票；
    - 未抵扣的 SLA 赔付在本期统一抵扣，抵扣后金额为 0 时不生成发票。
    """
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

    gross_amount, invoice_quantity, period_deliveries = _billing_basis(
        subscription, period_start, period_end,
    )
    credits = list(
        SubscriptionDelivery.objects.select_for_update().filter(
            subscription=subscription,
            sla_state=SubscriptionDelivery.SlaState.BREACHED,
            credit_applied_at__isnull=True,
            credit_amount__gt=0,
            status__in=(
                SubscriptionDelivery.Status.DELIVERED,
                SubscriptionDelivery.Status.INVOICED,
            ),
        ).order_by('period_start', 'id')
    )
    credit_total = sum((row.credit_amount for row in credits), Decimal('0'))
    credit_applied = min(credit_total, gross_amount)
    net_amount = _money(gross_amount - credit_applied)
    tax_amount = _money(net_amount * subscription.tax_rate)
    total_amount = net_amount + tax_amount

    seq = subscription.billings.count() + 1
    billing = SubscriptionBilling.objects.create(
        subscription=subscription, seq=seq,
        period_start=period_start, period_end=period_end,
        due_date=doc_date or timezone.localdate(),
        gross_amount=gross_amount, credit_amount=credit_applied,
        amount=net_amount, tax_amount=tax_amount, total_amount=total_amount,
        status=SubscriptionBilling.Status.PENDING,
    )

    invoice = None
    if net_amount > 0:
        unit_price = (net_amount / invoice_quantity).quantize(
            UNIT_PRICE, rounding=ROUND_HALF_UP,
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
            quantity=invoice_quantity,
            unit_price=unit_price,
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
        billing.amount = invoice.net_amount
        billing.tax_amount = invoice.tax_amount
        billing.total_amount = invoice.total_amount
        billing.credit_amount = _money(gross_amount - billing.amount)

    billed_at = timezone.now()
    billing.invoice = invoice
    billing.status = SubscriptionBilling.Status.INVOICED
    billing.invoiced_at = billed_at
    billing.save(update_fields=[
        'invoice', 'status', 'invoiced_at', 'amount', 'tax_amount',
        'total_amount', 'credit_amount',
    ])

    if period_deliveries:
        for delivery in period_deliveries:
            delivery.status = SubscriptionDelivery.Status.INVOICED
            delivery.billing = billing
            delivery.invoice = invoice
            delivery.save(update_fields=['status', 'billing', 'invoice', 'updated_at'])
    for delivery in credits:
        delivery.credit_applied_at = billed_at
        if delivery.billing_id is None:
            delivery.billing = billing
        delivery.save(update_fields=['credit_applied_at', 'billing', 'updated_at'])

    subscription.next_billing_date = next_start
    subscription.last_billed_at = billed_at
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
