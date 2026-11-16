"""专款基金（spec §5.8）：付款占用、限制校验、冲销释放与 API。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import AcctSchema
from common_doc.models import Currency
from finance.fund_services import use_fund_for_payment
from finance.models import Fund, FundUsage, Payment
from finance.services import create_payment, reverse_payment_document
from partners.models import BusinessPartner

User = get_user_model()

DOC_DATE = date(2035, 6, 15)


class FundTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.usd = Currency.objects.get(code='USD')
        cls.supplier = BusinessPartner.objects.create(
            name='基金供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.other = BusinessPartner.objects.create(
            name='其他供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.admin = User.objects.create_superuser('fund_admin', 'fund@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('fund_plain', 'fplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def setUp(self):
        self.fund = Fund.objects.create(
            code='FUND-1', name='技改专款', purpose='设备技改',
            total_amount=Decimal('1000.00'), currency=self.cny,
            date_from=date(2035, 1, 1), date_to=date(2035, 12, 31),
            partner=self.supplier, status=Fund.Status.ACTIVE,
        )

    def pay(self, amount='300.00', *, fund=None, partner=None, currency=None,
            rate='1', doc_date=DOC_DATE):
        return create_payment(
            direction=Payment.Direction.PAY,
            partner=partner or self.supplier,
            amount=Decimal(amount),
            operator=self.admin,
            doc_date=doc_date,
            currency=currency or self.cny,
            conversion_rate=Decimal(rate),
            fund=fund if fund is not None else self.fund,
        )

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class FundServiceTest(FundTestBase):
    def test_payment_occupies_fund(self):
        payment = self.pay()
        self.assertEqual(payment.fund_id, self.fund.pk)
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.used_amount, Decimal('300.00'))
        self.assertEqual(self.fund.remaining, Decimal('700.00'))
        usage = FundUsage.objects.get(payment=payment)
        self.assertEqual(usage.amount, Decimal('300.00'))
        self.assertEqual(usage.fund_id, self.fund.pk)
        self.assertEqual(usage.doc_no, payment.doc_no)

    def test_payment_over_remaining_rejected(self):
        self.pay()
        with self.assertRaises(ValueError) as ctx:
            self.pay('800.00')
        self.assertIn('超出额度', str(ctx.exception))
        self.assertEqual(Payment.objects.count(), 1)
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.used_amount, Decimal('300.00'))

    def test_closed_fund_rejected(self):
        self.fund.status = Fund.Status.CLOSED
        self.fund.save(update_fields=['status'])
        with self.assertRaises(ValueError):
            self.pay()
        self.assertEqual(Payment.objects.count(), 0)

    def test_only_payment_direction_allowed(self):
        with self.assertRaises(ValueError):
            create_payment(
                direction=Payment.Direction.RECEIVE,
                partner=self.supplier,
                amount=Decimal('100.00'),
                operator=self.admin,
                doc_date=DOC_DATE,
                fund=self.fund,
            )
        self.assertEqual(FundUsage.objects.count(), 0)

    def test_currency_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            self.pay('100.00', currency=self.usd, rate='7.2')
        self.assertEqual(FundUsage.objects.count(), 0)

    def test_date_range_enforced(self):
        with self.assertRaises(ValueError):
            self.pay('100.00', doc_date=date(2036, 1, 5))
        self.assertEqual(FundUsage.objects.count(), 0)

    def test_partner_restriction_enforced(self):
        with self.assertRaises(ValueError):
            self.pay('100.00', partner=self.other)
        self.assertEqual(FundUsage.objects.count(), 0)

    def test_reverse_releases_fund(self):
        payment = self.pay()
        reverse_payment_document(payment, operator=self.admin)
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.used_amount, Decimal('0'))
        self.assertEqual(FundUsage.objects.count(), 0)
        payment.refresh_from_db()
        self.assertEqual(payment.fund_id, self.fund.pk)

    def test_use_fund_is_idempotent(self):
        payment = self.pay()
        self.fund.refresh_from_db()
        use_fund_for_payment(payment, operator=self.admin)
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.used_amount, Decimal('300.00'))
        self.assertEqual(FundUsage.objects.count(), 1)


class FundApiTest(FundTestBase):
    def test_permissions_and_crud(self):
        list_url = '/api/finance/funds/'
        self.assertEqual(APIClient().get(list_url).status_code, 401)
        self.assertEqual(self.auth(self.plain_token).get(list_url).status_code, 403)
        admin = self.auth()
        res = admin.post(list_url, {
            'code': 'FUND-API', 'name': '接口专款', 'total_amount': '500.00',
            'currency': self.cny.pk, 'status': 'active',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        pk = res.data['id']
        self.assertEqual(res.data['remaining'], '500.00')
        res = admin.get(f'{list_url}{pk}/')
        self.assertEqual(res.status_code, 200)
        res = admin.post(f'{list_url}{pk}/action/', {'action': 'close'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['status'], Fund.Status.CLOSED)
        res = admin.delete(f'{list_url}{pk}/')
        self.assertEqual(res.status_code, 204)

    def test_payment_with_fund_and_usages(self):
        admin = self.auth()
        res = admin.post('/api/finance/payments/', {
            'direction': 'pay', 'partner': self.supplier.pk, 'amount': '200.00',
            'doc_date': str(DOC_DATE), 'fund': self.fund.pk,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['fund'], self.fund.pk)
        payment_id = res.data['id']
        self.fund.refresh_from_db()
        self.assertEqual(self.fund.used_amount, Decimal('200.00'))

        res = admin.get(f'/api/finance/funds/{self.fund.pk}/usages/')
        self.assertEqual(res.status_code, 200, res.data)
        usages = res.data['results'] if isinstance(res.data, dict) else res.data
        self.assertEqual(len(usages), 1)
        self.assertEqual(usages[0]['payment'], payment_id)
        self.assertEqual(usages[0]['amount'], '200.00')

    def test_over_budget_payment_api_returns_400(self):
        admin = self.auth()
        res = admin.post('/api/finance/payments/', {
            'direction': 'pay', 'partner': self.supplier.pk, 'amount': '1500.00',
            'doc_date': str(DOC_DATE), 'fund': self.fund.pk,
        }, format='json')
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('超出额度', str(res.data))
        self.assertEqual(Payment.objects.count(), 0)
