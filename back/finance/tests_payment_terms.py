"""M3-1 账期主数据测试：模型标签 / API CRUD / 权限。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import PaymentTerm

User = get_user_model()


class PaymentTermModelTest(TestCase):
    def test_label_plain(self):
        term = PaymentTerm.objects.create(code='NET30', name='月结 30 天', net_days=30)
        self.assertEqual(term.label, '净 30 天')

    def test_label_with_cash_discount(self):
        term = PaymentTerm.objects.create(
            code='2-10-NET30', name='2/10 净 30', net_days=30,
            discount_days=10, discount_percent=Decimal('2'),
        )
        self.assertIn('10', term.label)
        self.assertIn('2', term.label)


class PaymentTermApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='term-admin', password='x')
        self.plain = User.objects.create_user(username='term-plain', password='x')
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}',
        )
        self.plain_client = APIClient()
        self.plain_client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}',
        )

    def test_anonymous_401_and_plain_403(self):
        self.assertEqual(APIClient().get('/api/finance/payment-terms/').status_code, 401)
        self.assertEqual(self.plain_client.get('/api/finance/payment-terms/').status_code, 403)
        self.assertEqual(
            self.plain_client.post('/api/finance/payment-terms/create/', {
                'code': 'X', 'name': 'X',
            }, format='json').status_code,
            403,
        )

    def test_crud(self):
        resp = self.client.post('/api/finance/payment-terms/create/', {
            'code': 'NET45', 'name': '45 天账期', 'net_days': 45,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        term_id = resp.data['id']
        self.assertEqual(resp.data['label'], '净 45 天')

        resp = self.client.get('/api/finance/payment-terms/?q=NET45')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)

        resp = self.client.put(f'/api/finance/payment-terms/{term_id}/update/', {
            'discount_days': 7, 'discount_percent': '1.5',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(Decimal(resp.data['discount_percent']), Decimal('1.5'))

        resp = self.client.put(f'/api/finance/payment-terms/{term_id}/update/', {
            'discount_percent': '120',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

        resp = self.client.get(f'/api/finance/payment-terms/{term_id}/')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.delete(f'/api/finance/payment-terms/{term_id}/delete/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(PaymentTerm.objects.filter(pk=term_id).exists())
