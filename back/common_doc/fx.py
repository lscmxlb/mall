"""汇率折算服务（spec §4.6/§5.4）：外币金额按业务日期折算本位币，供过账引擎使用。"""
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from .models import ConversionRate, Currency, RateType


class FxError(ValueError):
    """币种缺失/未维护汇率/金额非法。"""


def coerce_currency(value):
    if isinstance(value, Currency):
        return value
    if value in (None, ''):
        raise FxError('币种不能为空')
    code = str(value).strip().upper()
    currency = Currency.objects.filter(code=code).first()
    if currency is None:
        currency = Currency.objects.filter(pk=value).first() if str(value).isdigit() else None
    if currency is None:
        raise FxError(f'币种不存在: {value}')
    return currency


def base_currency():
    """本位币：会计档案结算货币优先，其次 Currency.is_base，最后 CNY。"""
    from finance.models import AccountingProfile

    profile = AccountingProfile.objects.first()
    code = (getattr(profile, 'currency', '') or '').strip().upper() if profile else ''
    if code:
        currency = Currency.objects.filter(code=code).first()
        if currency is not None:
            return currency
    currency = Currency.objects.filter(is_base=True, is_active=True).order_by('code').first()
    if currency is not None:
        return currency
    return Currency.objects.filter(code='CNY').first()


def base_currency_code():
    currency = base_currency()
    return currency.code if currency is not None else 'CNY'


def get_rate(from_currency, to_currency, rate_date=None, rate_type=RateType.SPOT):
    """取「不晚于业务日期」的最新汇率（乘率/除率折算后的系数）。"""
    src = coerce_currency(from_currency)
    dst = coerce_currency(to_currency)
    if src.pk == dst.pk:
        return Decimal(1)
    as_of = rate_date or timezone.localdate()
    filters = {'from_currency': src, 'to_currency': dst, 'rate_type': rate_type,
               'rate_date__lte': as_of}
    row = ConversionRate.objects.filter(**filters).order_by('-rate_date', '-id').first()
    if row is not None:
        return row.multiply / row.divide
    filters['from_currency'], filters['to_currency'] = dst, src
    row = ConversionRate.objects.filter(**filters).order_by('-rate_date', '-id').first()
    if row is not None:
        return row.divide / row.multiply
    raise FxError(f'未维护汇率: {src.code} -> {dst.code}（{as_of}，{rate_type}）')


def quantize_amount(amount, currency):
    precision = getattr(currency, 'precision', None)
    precision = 2 if precision is None else precision
    return Decimal(amount).quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP)


def convert_amount(amount, from_currency, to_currency, rate_date=None, rate_type=RateType.SPOT):
    src = coerce_currency(from_currency)
    dst = coerce_currency(to_currency)
    converted = Decimal(amount) * get_rate(src, dst, rate_date=rate_date, rate_type=rate_type)
    return quantize_amount(converted, dst)


def to_base_amount(amount, currency=None, rate_date=None, rate_type=RateType.SPOT):
    """外币金额折算本位币；currency 为空时视为已是本位币。"""
    base = base_currency()
    if base is None:
        raise FxError('未配置本位币')
    if currency in (None, ''):
        return quantize_amount(amount, base)
    return convert_amount(amount, currency, base, rate_date=rate_date, rate_type=rate_type)
