"""M3-1 价格主数据测试：版本有效期 / 客户与阶梯价 / 折扣方案 / 公式注册表 / API。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from common_doc.models import Currency
from partners.models import BusinessPartner
from products.models import Product, Sku

from . import services
from .models import DiscountBreak, DiscountSchema, PriceList, PriceListVersion, ProductPrice

User = get_user_model()


def _currency():
    return Currency.objects.get_or_create(
        code='CNY', defaults={'name': '人民币', 'symbol': '¥', 'is_base': True},
    )[0]


def _sku(code='SKU-PRICE-TEST', price='10'):
    product = Product.objects.create(title=f'价格测试 {code}')
    return Sku.objects.create(product=product, code=code, price=Decimal(price))


def _list(code='SALES-TEST', priority=0, discount_schema=None):
    return PriceList.objects.create(
        code=code, name=f'价目表 {code}', list_type=PriceList.ListType.SALES,
        currency=_currency(), priority=priority, discount_schema=discount_schema,
    )


def _version(price_list, *, version_no=1, valid_from=None, valid_to=None,
             mode=PriceListVersion.PricingMode.FIXED):
    return PriceListVersion.objects.create(
        price_list=price_list, version_no=version_no,
        valid_from=valid_from or date.today() - timedelta(days=1),
        valid_to=valid_to, pricing_mode=mode,
    )


class PriceResolveTest(TestCase):
    def setUp(self):
        self.sku = _sku()
        self.partner = BusinessPartner.objects.create(code='C-PRICE-1', name='客户甲')
        self.price_list = _list()
        self.version = _version(self.price_list)

    def test_fixed_price_basic(self):
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('12.345678'))
        result = services.resolve_price(self.sku, qty=Decimal('1'))
        self.assertEqual(result['price_list'], self.price_list)
        self.assertEqual(result['base_price'], Decimal('12.345678'))
        self.assertEqual(result['final_price'], Decimal('12.345678'))
        self.assertEqual(result['discount_percent'], Decimal('0'))

    def test_qty_must_be_positive(self):
        with self.assertRaises(services.PricingError):
            services.resolve_price(self.sku, qty=Decimal('0'))

    def test_no_price_raises(self):
        with self.assertRaises(services.PricingError):
            services.resolve_price(self.sku, qty=Decimal('1'))

    def test_expired_version_ignored(self):
        expired = _version(
            self.price_list, version_no=2,
            valid_from=date.today() - timedelta(days=30),
            valid_to=date.today() - timedelta(days=10),
        )
        ProductPrice.objects.create(version=expired, sku=self.sku, price=Decimal('99'))
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('10'))
        result = services.resolve_price(self.sku, qty=Decimal('1'))
        self.assertEqual(result['version'], self.version)
        self.assertEqual(result['final_price'], Decimal('10'))

    def test_latest_valid_version_wins(self):
        newer = _version(
            self.price_list, version_no=2,
            valid_from=date.today() - timedelta(days=1),
        )
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('10'))
        ProductPrice.objects.create(version=newer, sku=self.sku, price=Decimal('8'))
        result = services.resolve_price(self.sku, qty=Decimal('1'))
        self.assertEqual(result['version'], newer)
        self.assertEqual(result['final_price'], Decimal('8'))

    def test_priority_between_price_lists(self):
        low = self.price_list
        high = _list(code='SALES-HIGH', priority=10)
        high_version = _version(high)
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('20'))
        ProductPrice.objects.create(version=high_version, sku=self.sku, price=Decimal('15'))
        result = services.resolve_price(self.sku, qty=Decimal('1'))
        self.assertEqual(result['price_list'], high)
        self.assertEqual(result['final_price'], Decimal('15'))
        self.assertIsNotNone(low.pk)

    def test_partner_price_overrides_generic(self):
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('10'))
        ProductPrice.objects.create(
            version=self.version, sku=self.sku, partner=self.partner, price=Decimal('8'),
        )
        generic = services.resolve_price(self.sku, qty=Decimal('1'))
        specific = services.resolve_price(self.sku, qty=Decimal('1'), partner=self.partner)
        self.assertEqual(generic['final_price'], Decimal('10'))
        self.assertEqual(specific['final_price'], Decimal('8'))

    def test_tiered_min_qty(self):
        ProductPrice.objects.create(
            version=self.version, sku=self.sku, min_qty=Decimal('1'), price=Decimal('10'),
        )
        ProductPrice.objects.create(
            version=self.version, sku=self.sku, min_qty=Decimal('100'), price=Decimal('9'),
        )
        self.assertEqual(
            services.resolve_price(self.sku, qty=Decimal('99'))['final_price'], Decimal('10'),
        )
        self.assertEqual(
            services.resolve_price(self.sku, qty=Decimal('100'))['final_price'], Decimal('9'),
        )

    def test_currency_filter(self):
        usd = Currency.objects.get_or_create(code='USD', defaults={'name': '美元', 'symbol': '$'})[0]
        self.assertEqual(_currency().code, 'CNY')
        ProductPrice.objects.create(version=self.version, sku=self.sku, price=Decimal('10'))
        with self.assertRaises(services.PricingError):
            services.resolve_price(self.sku, qty=Decimal('1'), currency=usd)
        result = services.resolve_price(self.sku, qty=Decimal('1'), currency=_currency())
        self.assertEqual(result['currency'].code, 'CNY')

    def test_purchase_list_not_used_for_sales(self):
        purchase_list = PriceList.objects.create(
            code='PUR-TEST', name='采购价目表', list_type=PriceList.ListType.PURCHASE,
            currency=_currency(),
        )
        purchase_version = _version(purchase_list)
        ProductPrice.objects.create(
            version=purchase_version, sku=self.sku, price=Decimal('5'),
        )
        with self.assertRaises(services.PricingError):
            services.resolve_price(self.sku, qty=Decimal('1'), list_type='sales')
        result = services.resolve_price(self.sku, qty=Decimal('1'), list_type='purchase')
        self.assertEqual(result['final_price'], Decimal('5'))


class DiscountTest(TestCase):
    def setUp(self):
        self.sku = _sku('SKU-PRICE-DISC')
        self.partner = BusinessPartner.objects.create(code='C-PRICE-2', name='客户乙')
        self.schema = DiscountSchema.objects.create(
            code='DS-TIER', name='阶梯折扣', schema_type=DiscountSchema.SchemaType.TIERED,
        )
        DiscountBreak.objects.create(
            schema=self.schema, seq=1, min_qty=Decimal('10'), max_qty=Decimal('99'),
            discount_percent=Decimal('5'),
        )
        DiscountBreak.objects.create(
            schema=self.schema, seq=2, min_qty=Decimal('100'),
            discount_percent=Decimal('10'),
        )
        self.price_list = _list(discount_schema=self.schema)
        self.version = _version(self.price_list)
        ProductPrice.objects.create(
            version=self.version, sku=self.sku, price=Decimal('100'),
        )

    def test_discount_by_qty(self):
        small = services.resolve_price(self.sku, qty=Decimal('20'))
        large = services.resolve_price(self.sku, qty=Decimal('120'))
        self.assertEqual(small['discount_percent'], Decimal('5'))
        self.assertEqual(small['final_price'], Decimal('95'))
        self.assertEqual(large['discount_percent'], Decimal('10'))
        self.assertEqual(large['final_price'], Decimal('90'))

    def test_below_first_break_no_discount(self):
        result = services.resolve_price(self.sku, qty=Decimal('9'))
        self.assertEqual(result['discount_percent'], Decimal('0'))
        self.assertEqual(result['final_price'], Decimal('100'))

    def test_partner_break_only_applies_to_that_partner(self):
        other = BusinessPartner.objects.create(code='C-PRICE-3', name='客户丙')
        DiscountBreak.objects.create(
            schema=self.schema, seq=3, min_qty=Decimal('0'),
            discount_percent=Decimal('50'), partner=self.partner,
        )
        self.assertEqual(
            services.resolve_price(self.sku, qty=Decimal('1'), partner=self.partner)['final_price'],
            Decimal('50'),
        )
        self.assertEqual(
            services.resolve_price(self.sku, qty=Decimal('1'), partner=other)['final_price'],
            Decimal('100'),
        )


class FormulaRegistryTest(TestCase):
    def setUp(self):
        self.sku = _sku('SKU-PRICE-FORMULA')
        self.price_list = _list(code='SALES-FORMULA')
        self.version = _version(
            self.price_list, mode=PriceListVersion.PricingMode.FLOATING,
        )
        ProductPrice.objects.create(
            version=self.version, sku=self.sku, price=Decimal('500'),
        )

    def tearDown(self):
        services.FORMULA_RESOLVERS.pop(PriceListVersion.PricingMode.FLOATING, None)

    def test_unregistered_mode_raises(self):
        with self.assertRaises(services.PricingError):
            services.resolve_price(self.sku, qty=Decimal('1'))
        services.register_formula_resolver('floating', lambda *, price, **ctx: Decimal(price) + 20)
        # 注册后允许（下一期大宗交易按此方式接入指数+升贴水）
        result = services.resolve_price(self.sku, qty=Decimal('1'))
        self.assertEqual(result['final_price'], Decimal('520'))

    def test_register_rejects_non_callable(self):
        with self.assertRaises(TypeError):
            services.register_formula_resolver('floating', 'not-callable')


class PricingApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='pricing-admin', password='x')
        self.plain = User.objects.create_user(username='pricing-plain', password='x')
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}',
        )
        self.plain_client = APIClient()
        self.plain_client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}',
        )
        self.sku = _sku('SKU-PRICE-API')
        self.currency = _currency()

    def test_anonymous_401(self):
        self.assertEqual(APIClient().get('/api/pricing/lists/').status_code, 401)
        self.assertEqual(APIClient().get('/api/pricing/quote/').status_code, 401)

    def test_plain_user_403(self):
        self.assertEqual(self.plain_client.get('/api/pricing/lists/').status_code, 403)
        self.assertEqual(self.plain_client.get('/api/pricing/quote/').status_code, 403)

    def test_full_crud_and_quote(self):
        resp = self.client.post('/api/pricing/lists/create/', {
            'code': 'SALES-API', 'name': 'API 价目表', 'list_type': 'sales',
            'currency': self.currency.pk, 'priority': 5,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        list_id = resp.data['id']
        self.assertEqual(resp.data['currency_code'], 'CNY')

        resp = self.client.post(f'/api/pricing/lists/{list_id}/versions/create/', {
            'valid_from': date.today().isoformat(),
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        version_id = resp.data['id']

        resp = self.client.post(f'/api/pricing/versions/{version_id}/prices/', {
            'sku': self.sku.pk, 'min_qty': '1', 'price': '88.500000',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        price_id = resp.data['id']

        resp = self.client.get(
            f'/api/pricing/quote/?sku_id={self.sku.pk}&qty=2&list_type=sales',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['price_list_code'], 'SALES-API')
        self.assertEqual(Decimal(resp.data['final_price']), Decimal('88.5'))

        resp = self.client.put(f'/api/pricing/prices/{price_id}/', {
            'price': '90',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(Decimal(resp.data['price']), Decimal('90'))

        resp = self.client.get(f'/api/pricing/lists/{list_id}/')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.delete(f'/api/pricing/lists/{list_id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(PriceList.objects.filter(pk=list_id).exists())

    def test_duplicate_version_rejected(self):
        price_list = _list(code='SALES-DUP')
        _version(price_list, version_no=1)
        resp = self.client.post(f'/api/pricing/lists/{price_list.pk}/versions/create/', {
            'version_no': 1, 'valid_from': date.today().isoformat(),
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_discount_crud(self):
        resp = self.client.post('/api/pricing/discount-schemas/create/', {
            'code': 'DS-API', 'name': 'API 折扣', 'schema_type': 'tiered',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        schema_id = resp.data['id']

        resp = self.client.post(
            f'/api/pricing/discount-schemas/{schema_id}/breaks/create/', {
                'seq': 1, 'min_qty': '10', 'max_qty': '50', 'discount_percent': '3',
            }, format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        break_id = resp.data['id']

        resp = self.client.get(f'/api/pricing/discount-schemas/{schema_id}/breaks/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(len(resp.data['results']), 1)

        resp = self.client.put(f'/api/pricing/breaks/{break_id}/', {
            'discount_percent': '101',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

        resp = self.client.delete(f'/api/pricing/breaks/{break_id}/')
        self.assertEqual(resp.status_code, 200)

    def test_quote_validation_errors(self):
        resp = self.client.get('/api/pricing/quote/')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get('/api/pricing/quote/?sku_id=999999&qty=1')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get(f'/api/pricing/quote/?sku_id={self.sku.pk}&qty=abc')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get(f'/api/pricing/quote/?sku_id={self.sku.pk}&list_type=bad')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get(f'/api/pricing/quote/?sku_id={self.sku.pk}&date=2026-13-01')
        self.assertEqual(resp.status_code, 400)
