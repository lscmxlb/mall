from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import StoredCard, StoredCardFace

User = get_user_model()


class StoredCardApiTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.customer = User.objects.create_user(username='customer', password='x')
        self.owner = User.objects.create_user(username='owner', password='x')
        self.staff_token = Token.objects.create(user=self.staff)
        self.customer_token = Token.objects.create(user=self.customer)
        self.face = StoredCardFace.objects.create(
            name='50元卡', face_value=Decimal('50.00'), sale_price=Decimal('45.00'),
            reward_ratio=Decimal('20.00'), status=1,
        )

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_admin_creates_batch_then_customer_redeems(self):
        self.auth(self.customer_token)
        response = self.client.post('/api/stored-cards/batches/', {
            'face': self.face.pk, 'total': 1,
        }, format='json')
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post('/api/stored-cards/batches/', {
            'face': self.face.pk, 'total': 1, 'owner': self.owner.pk,
            'owner_name': '杨东', 'division_uid': 12,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        batch_id = response.data['id']
        issued = response.data['issued']
        self.assertEqual(len(issued), 1)
        self.assertEqual(len(issued[0]['key']), 12)

        response = self.client.get(f'/api/stored-cards/batches/{batch_id}/print_keys/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['items'][0]['key'], issued[0]['key'])

        response = self.client.post(f'/api/stored-cards/batches/{batch_id}/enable/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['enabled_status'], 1)

        self.auth(self.customer_token)
        response = self.client.post('/api/stored-cards/cards/redeem/', {
            'card_no': issued[0]['card_no'], 'key': issued[0]['key'],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 1)
        self.assertEqual(response.data['reward']['reward_amount'], '10.00')

        response = self.client.post('/api/stored-cards/cards/redeem/', {
            'card_no': issued[0]['card_no'], 'key': issued[0]['key'],
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['created'])

        response = self.client.get('/api/stored-cards/cards/summary/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['total'], 1)
        self.assertEqual(response.data['redeemed_value'], '50.00')

    def test_online_issue_idempotent_and_admin_only(self):
        self.auth(self.customer_token)
        response = self.client.post('/api/stored-cards/cards/issue_online/', {
            'face': self.face.pk, 'pay_order_id': 9001,
        }, format='json')
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post('/api/stored-cards/cards/issue_online/', {
            'face': self.face.pk, 'pay_order_id': 9001, 'pay_user': self.customer.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        card_id = response.data['id']
        response = self.client.post('/api/stored-cards/cards/issue_online/', {
            'face': self.face.pk, 'pay_order_id': 9001, 'pay_user': self.customer.pk,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['id'], card_id)
        self.assertFalse(response.data['created'])
        self.assertEqual(StoredCard.objects.count(), 1)

        response = self.client.post(f'/api/stored-cards/cards/{card_id}/void/', {'remark': '测试作废'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 3)

    def test_member_card_batch_and_redeem(self):
        now = timezone.now()
        self.auth(self.staff_token)
        response = self.client.post('/api/stored-cards/member-card-batches/', {
            'title': '七天体验卡', 'total': 1, 'status': 1,
            'use_start_time': (now - timedelta(hours=1)).isoformat(),
            'use_end_time': (now + timedelta(days=7)).isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        issued = response.data['issued'][0]

        self.auth(self.customer_token)
        response = self.client.post('/api/stored-cards/member-cards/redeem/', {
            'card_number': issued['card_number'], 'password': issued['password'],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 1)

        response = self.client.get('/api/stored-cards/member-cards/')
        self.assertEqual(response.data['count'], 1)