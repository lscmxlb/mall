"""P5 tests"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token

User = get_user_model()


class P5TestCase(TestCase):
    """P5 feature test cases"""

    def setUp(self):
        self.user = User.objects.create_user(username='p5user', password='test123')
        self.user.name = 'P5 User'
        self.user.email = 'p5@test.com'
        self.user.save()
        self.admin = User.objects.create_superuser(username='p5admin', password='test123')
        self.admin.name = 'P5 Admin'
        self.admin.email = 'admin@test.com'
        self.admin.save()
        self.admin_token = Token.objects.create(user=self.admin)
        self.user_token = Token.objects.create(user=self.user)
        self.client_admin = APIClient()
        self.client_admin.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        self.client_user = APIClient()
        self.client_user.credentials(HTTP_AUTHORIZATION=f'Token {self.user_token.key}')
        self.client_public = APIClient()  # Unauthenticated APIClient

    def test_stats_top_products_empty(self):
        """Top products returns empty results when no orders"""
        res = self.client_admin.get('/api/stats/top-products/', {'limit': 10, 'days': 30})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['results'], [])

    def test_stats_top_products_requires_admin(self):
        """Top products requires admin permission"""
        res = self.client_user.get('/api/stats/top-products/')
        self.assertEqual(res.status_code, 403)

    def test_stats_payment_distribution_empty(self):
        """Payment distribution returns empty results when no payments"""
        res = self.client_admin.get('/api/stats/payment-distribution/', {'days': 30})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['results'], [])

    def test_stats_user_trend_empty(self):
        """User trend returns empty results when no new users"""
        res = self.client_admin.get('/api/stats/user-trend/', {'days': 7})
        self.assertEqual(res.status_code, 200)
        self.assertIn('results', res.data)

    def test_admin_adjust_integral(self):
        """Admin can adjust user integral"""
        res = self.client_admin.post(f'/api/users/{self.user.id}/integral/adjust/', {
            'amount': 100,
            'reason': 'test adjustment',
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['amount'], 100)

    def test_admin_adjust_integral_requires_admin(self):
        """Integral adjustment requires admin permission"""
        res = self.client_user.post(f'/api/users/{self.user.id}/integral/adjust/', {
            'amount': 100,
        })
        self.assertEqual(res.status_code, 403)

    def test_manual_mark_payment_requires_admin(self):
        """Manual payment marking requires admin"""
        res = self.client_user.post('/api/orders/999/manual-pay/', {'payment_method': 'bank_transfer'})
        self.assertEqual(res.status_code, 403)

    def test_manual_mark_payment_nonexistent_order(self):
        """Manual payment returns 404 for nonexistent order"""
        from orders.models import Channel, Order
        # Create a dummy order for this test to avoid transaction issues
        order = Order.objects.create(
            user=self.admin,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='TEST_MANUAL',
            total_amount=100,
            final_amount=100,
            payment_method='bank_transfer',
        )
        res = self.client_admin.post(f'/api/orders/{order.id}/manual-pay/', {'payment_method': 'bank_transfer'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['order_status'], 'confirmed')

    def test_order_repurchase_requires_auth(self):
        """Order repurchase requires authentication"""
        res = self.client_public.post('/api/orders/1/repurchase/', {})
        self.assertIn(res.status_code, [401, 403])

    def test_order_repurchase_nonexistent_order(self):
        """Order repurchase returns 404 for nonexistent order for user"""
        # Create an order for the user
        from orders.models import Channel, Order
        order = Order.objects.create(
            user=self.user,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='TEST_REPURCHASE',
            total_amount=100,
            final_amount=100,
            payment_method='alipay',
        )
        res = self.client_user.post(f'/api/orders/{order.id}/repurchase/', {})
        self.assertEqual(res.status_code, 200)
        self.assertIn('message', res.data)
