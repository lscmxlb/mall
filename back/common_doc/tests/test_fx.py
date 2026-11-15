"""汇率折算服务（spec §4.6/§5.4）。"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from common_doc import fx
from common_doc.models import ConversionRate, Currency


def ensure_currency(code, name, precision=2, is_base=False):
    currency, _ = Currency.objects.get_or_create(
        code=code,
        defaults={'name': name, 'precision': precision, 'is_base': is_base},
    )
    return currency


def ensure_rate(from_currency, to_currency, rate_date, multiply, divide=1, rate_type='spot'):
    return ConversionRate.objects.get_or_create(
        from_currency=from_currency, to_currency=to_currency,
        rate_date=rate_date, rate_type=rate_type,
        defaults={'multiply': Decimal(str(multiply)), 'divide': Decimal(str(divide))},
    )[0]


class FxConversionTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cny = ensure_currency('CNY', '人民币', is_base=True)
        cls.usd = ensure_currency('USD', '美元')
        cls.eur = ensure_currency('EUR', '欧元')
        cls.jpy = ensure_currency('JPY', '日元', precision=0)
        ensure_rate(cls.usd, cls.cny, date(2026, 1, 1), '7.1')
        ensure_rate(cls.usd, cls.cny, date(2026, 6, 1), '7.2')
        ensure_rate(cls.eur, cls.cny, date(2026, 1, 1), '7.8')
        ensure_rate(cls.usd, cls.jpy, date(2026, 1, 1), '150')

    def test_base_currency(self):
        self.assertEqual(fx.base_currency_code(), 'CNY')

    def test_same_currency_rate_is_one(self):
        self.assertEqual(fx.get_rate(self.cny, self.cny), Decimal('1'))

    def test_latest_rate_not_after_date(self):
        self.assertEqual(fx.get_rate(self.usd, self.cny, rate_date=date(2026, 3, 1)), Decimal('7.1'))
        self.assertEqual(fx.get_rate(self.usd, self.cny, rate_date=date(2026, 7, 1)), Decimal('7.2'))

    def test_default_date_uses_latest(self):
        self.assertEqual(fx.get_rate(self.usd, self.cny), Decimal('7.2'))

    def test_missing_rate_before_first_date(self):
        with self.assertRaises(fx.FxError):
            fx.get_rate(self.usd, self.cny, rate_date=date(2025, 12, 31))

    def test_inverse_rate(self):
        rate = fx.get_rate(self.cny, self.usd, rate_date=date(2026, 2, 1))
        self.assertEqual(rate, Decimal('1') / Decimal('7.1'))
        self.assertEqual(fx.convert_amount(Decimal('710'), self.cny, self.usd,
                                           rate_date=date(2026, 2, 1)), Decimal('100.00'))

    def test_convert_amount_precision(self):
        self.assertEqual(fx.convert_amount(Decimal('100'), self.usd, self.cny,
                                           rate_date=date(2026, 1, 1)), Decimal('710.00'))
        # 日元精度 0
        self.assertEqual(fx.convert_amount(Decimal('1.4'), self.usd, self.jpy,
                                           rate_date=date(2026, 1, 1)), Decimal('210'))

    def test_to_base_amount(self):
        self.assertEqual(fx.to_base_amount(Decimal('100'), self.usd,
                                           rate_date=date(2026, 1, 1)), Decimal('710.00'))
        self.assertEqual(fx.to_base_amount(Decimal('100')), Decimal('100.00'))

    def test_rate_type_separation(self):
        with self.assertRaises(fx.FxError):
            fx.get_rate(self.usd, self.cny, rate_type='company')

    def test_unknown_currency(self):
        with self.assertRaises(fx.FxError):
            fx.coerce_currency('XXX')
