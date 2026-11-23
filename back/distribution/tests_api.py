from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from products.models import Product

from . import services
from .models import BrokerageMode, BrokerageRule

User = get_user_model()


class DistributionApiTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.u1 = User.objects.create_user(username='u1', password='x')
        self.u2 = User.objects.create_user(username='u2', password='x')
        self.u3 = User.objects.create_user(username='u3', password='x')
        self.staff_token = Token.objects.create(user=self.staff)
        self.u1_token = Token.objects.create(user=self.u1)
        self.u2_token = Token.objects.create(user=self.u2)
        self.u3_token = Token.objects.create(user=self.u3)
        self.product = Product.objects.create(title='17L 桶装水', content='test', created_by=self.staff)

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_rule_admin_only_and_bind_relation(self):
        self.auth(self.u1_token)
        response = self.client.post('/api/distribution/rules/', {
            'division_uid': 10, 'target_type': 2, 'target_id': self.u2.pk,
            'brokerage_mode': BrokerageMode.UNIFORM, 'brokerage_per_bucket': '2.00',
        }, format='json')
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post('/api/distribution/rules/', {
            'division_uid': 10, 'target_type': 2, 'target_id': self.u2.pk,
            'brokerage_mode': BrokerageMode.UNIFORM, 'brokerage_per_bucket': '2.00',
            'base_product': self.product.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        self.auth(self.u1_token)
        response = self.client.post('/api/distribution/relations/bind/', {'spreader': self.u2.pk}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        response = self.client.post('/api/distribution/relations/bind/', {'spreader': self.u2.pk}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['created'])
        response = self.client.post('/api/distribution/relations/bind/', {'spreader': self.u3.pk}, format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/distribution/relations/')
        self.assertEqual(response.data['count'], 1)

    def test_brokerage_log_visibility_and_summary(self):
        services.accrue_commission(self.u2, 12, source_type='order', source_id=700, title='佣金')
        self.auth(self.u2_token)
        response = self.client.get('/api/distribution/logs/')
        self.assertEqual(response.data['count'], 1)
        response = self.client.get('/api/distribution/logs/summary/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Decimal(response.data['available']), Decimal('12.00'))

        self.auth(self.u3_token)
        response = self.client.get('/api/distribution/logs/')
        self.assertEqual(response.data['count'], 0)
        response = self.client.get('/api/distribution/logs/summary/')
        self.assertEqual(Decimal(response.data['available']), Decimal('0'))

    def test_salesman_customer_and_account_flow(self):
        self.auth(self.u2_token)
        response = self.client.post('/api/distribution/salesman-customers/', {
            'customer_name': '客户甲', 'customer_phone': '13600000000',
            'customer': self.u3.pk, 'follow_status': 1,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        customer_id = response.data['id']
        self.assertEqual(response.data['salesman'], self.u2.pk)

        response = self.client.post(f'/api/distribution/salesman-customers/{customer_id}/visit/', {
            'follow_status': 3,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['visit_count'], 1)
        self.assertEqual(response.data['follow_status'], 3)

        self.auth(self.u3_token)
        response = self.client.get('/api/distribution/salesman-customers/')
        self.assertEqual(response.data['count'], 0)

        self.auth(self.u2_token)
        response = self.client.post('/api/distribution/salesman-accounts/gift/', {
            'order_sn': 'SO100', 'order_id': 1001, 'customer': self.u3.pk,
            'customer_name': '客户甲', 'bucket_num': 2, 'promo_fee': '4.00',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['salesman'], self.u2.pk)
        response = self.client.post('/api/distribution/salesman-accounts/gift/', {
            'order_sn': 'SO100', 'order_id': 1001, 'customer': self.u3.pk,
            'customer_name': '客户甲', 'bucket_num': 2, 'promo_fee': '4.00',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['created'])

        self.auth(self.staff_token)
        response = self.client.get('/api/distribution/salesman-accounts/')
        self.assertEqual(response.data['count'], 1)

    def test_spread_leader_and_group_apply_flow(self):
        self.auth(self.u1_token)
        response = self.client.post('/api/distribution/spread-applies/', {
            'real_name': '张三', 'phone': '13800000000', 'apply_leader': True,
            'leader_area': '南山区',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        apply_id = response.data['id']

        self.auth(self.staff_token)
        response = self.client.post(f'/api/distribution/spread-applies/{apply_id}/audit/', {
            'approve': True,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 1)
        self.assertIsNotNone(response.data['leader_apply'])

        self.auth(self.u2_token)
        response = self.client.post('/api/distribution/leader-applies/', {
            'name': '李四', 'phone': '13900000000', 'area': '福田区',
            'supervisor': self.staff.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        leader_id = response.data['id']
        self.auth(self.staff_token)
        response = self.client.post(f'/api/distribution/leader-applies/{leader_id}/audit/', {
            'approve': False, 'remark': '资料不全',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 2)

        self.auth(self.u3_token)
        response = self.client.post('/api/distribution/group-leader-applies/', {
            'apply_type': 1, 'payload': {'name': '网点A'},
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        group_id = response.data['id']
        self.auth(self.u2_token)
        response = self.client.post(f'/api/distribution/group-leader-applies/{group_id}/audit/', {
            'approve': True,
        }, format='json')
        self.assertEqual(response.status_code, 403)
        self.auth(self.staff_token)
        response = self.client.post(f'/api/distribution/group-leader-applies/{group_id}/audit/', {
            'approve': True,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 1)