from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase
from django.utils import timezone

from orders.models import Channel, Order

from .models import SplitAccount, SplitOrder, SplitRule

User = get_user_model()


class SplitApiTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.user = User.objects.create_user(username='customer', password='x')
        self.staff_token = Token.objects.create(user=self.staff)
        self.user_token = Token.objects.create(user=self.user)
        self.channel = Channel.objects.create(code='water', name='水业务')
        self.order = Order.objects.create(
            user=self.user, channel=self.channel, order_number='O202611230002',
            total_amount=Decimal('100.00'), final_amount=Decimal('100.00'),
            payment_method='wechat',
        )

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_non_admin_forbidden(self):
        self.auth(self.user_token)
        response = self.client.get('/api/water-split/accounts/')
        self.assertEqual(response.status_code, 403)
        response = self.client.post('/api/water-split/orders/', {}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_split_order_flow(self):
        self.auth(self.staff_token)
        response = self.client.post('/api/water-split/accounts/', {
            'account_name': 'A公司', 'account_type': 1, 'withdraw_fee_rate': '0.0100',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        account_a = response.data['id']
        response = self.client.post('/api/water-split/accounts/', {
            'account_name': 'B公司', 'account_type': 1, 'withdraw_fee_rate': '0.0100',
        }, format='json')
        account_b = response.data['id']

        response = self.client.post('/api/water-split/rules/', {
            'rule_name': '默认规则',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        rule_id = response.data['id']
        for account, percent in ((account_a, '60'), (account_b, '40')):
            response = self.client.post('/api/water-split/rule-items/', {
                'rule': rule_id, 'account': account, 'fund_pool_code': 'water_fee',
                'amount_mode': 2, 'amount_value': percent,
            }, format='json')
            self.assertEqual(response.status_code, 201)

        response = self.client.post('/api/water-split/orders/', {
            'order': self.order.pk, 'total_amount': '100.00',
            'pool_amounts': {'water_fee': '100'}, 'rule': rule_id,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        split_order_id = response.data['id']
        self.assertEqual(len(response.data['records']), 2)

        response = self.client.post(f'/api/water-split/orders/{split_order_id}/settle/', {}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['logs']), 2)

        response = self.client.post('/api/water-split/daily-reports/generate/', {
            'day': str(timezone.localdate()),
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertGreaterEqual(len(response.data), 1)

    def test_refund_api(self):
        self.auth(self.staff_token)
        account = SplitAccount.objects.create(account_name='A公司', account_type=1)
        rule = SplitRule.objects.create(rule_name='规则')
        from .models import AmountMode, SplitRuleItem
        SplitRuleItem.objects.create(
            rule=rule, account=account, fund_pool_code='water_fee',
            amount_mode=AmountMode.PERCENT, amount_value=Decimal('100'),
        )
        response = self.client.post('/api/water-split/orders/', {
            'order': self.order.pk, 'total_amount': '100.00',
            'pool_amounts': {'water_fee': '100'}, 'rule': rule.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        split_order_id = response.data['id']
        response = self.client.post(f'/api/water-split/orders/{split_order_id}/refund/', {
            'refund_price': '40.00', 'refund_id': 10,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['cum_ratio'], '0.400000')
        response = self.client.post(f'/api/water-split/orders/{split_order_id}/refund/', {
            'refund_price': '40.00', 'refund_id': 10,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(SplitOrder.objects.get(pk=split_order_id).refund_logs.count(), 1)