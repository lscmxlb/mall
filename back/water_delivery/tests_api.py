from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from products.models import Product
from store.models import Store
from water import services as water_services
from water.models import TicketAccount

from .models import DeliveryMan, DeliveryOrder, DeliveryStatus, LogisticsCompany, Vehicle

User = get_user_model()


class DeliveryApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='customer', password='x')
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.driver = User.objects.create_user(username='driver', password='x')
        self.customer_token = Token.objects.create(user=self.customer)
        self.staff_token = Token.objects.create(user=self.staff)
        self.driver_token = Token.objects.create(user=self.driver)
        self.product = Product.objects.create(title='17L 桶装水', content='test', created_by=self.staff)
        self.store = Store.objects.create(
            name='测试门店', code='S001', phone='13800000000',
            province='广东省', city='深圳市', district='南山区', address='科技园1号',
        )
        self.man = DeliveryMan.objects.create(user=self.driver, store=self.store, name='张三', phone='13900000000')
        self.company = LogisticsCompany.objects.create(company_name='快跑车队', phone='13700000000', store=self.store)
        self.vehicle = Vehicle.objects.create(
            company=self.company, store=self.store, plate_no='粤B12345',
            current_driver=self.man,
        )
        water_services.buy_ticket(self.customer, self.product, 10, order_id=1)
        self.account = TicketAccount.objects.get(user=self.customer, product=self.product)

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def create_order(self):
        self.auth(self.customer_token)
        response = self.client.post('/api/water-delivery/orders/', {
            'user': self.customer.pk,
            'store': self.store.pk,
            'product': self.product.pk,
            'product_name': self.product.title,
            'total_buckets': 2,
            'delivery_type': 2,
            'address_name': '李四',
            'address_phone': '13600000000',
            'lat': '22.540000',
            'lng': '113.930000',
            'total_amount': '60.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        return DeliveryOrder.objects.get(pk=response.data['id'])

    def test_customer_creates_and_sees_own_order(self):
        order = self.create_order()
        self.assertTrue(order.order_sn.startswith('WD'))
        self.assertEqual(order.user, self.customer)
        other = User.objects.create_user(username='other', password='x')
        other_token = Token.objects.create(user=other)
        self.auth(other_token)
        response = self.client.get('/api/water-delivery/orders/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)

    def test_non_admin_cannot_assign(self):
        order = self.create_order()
        self.auth(self.customer_token)
        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/assign/',
            {'delivery_man': self.man.pk}, format='json',
        )
        self.assertEqual(response.status_code, 403)

    def test_full_flow_api(self):
        order = self.create_order()
        self.auth(self.staff_token)
        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/assign/',
            {'delivery_man': self.man.pk}, format='json',
        )
        self.assertEqual(response.status_code, 200)

        self.auth(self.driver_token)
        response = self.client.post(f'/api/water-delivery/orders/{order.pk}/accept/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/api/water-delivery/orders/{order.pk}/start/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/deliver/',
            {'gps_lat': '22.540100', 'gps_lng': '113.930100', 'proof_photo': ['a.jpg']},
            format='json',
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/verify/',
            {'ticket_account': self.account.pk}, format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.account.refresh_from_db()
        self.assertEqual(self.account.remaining_buckets, 8)

        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/verify/',
            {'ticket_account': self.account.pk}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.account.refresh_from_db()
        self.assertEqual(self.account.remaining_buckets, 8)

    def test_other_driver_cannot_operate(self):
        order = self.create_order()
        self.auth(self.staff_token)
        self.client.post(
            f'/api/water-delivery/orders/{order.pk}/assign/',
            {'delivery_man': self.man.pk}, format='json',
        )
        other_driver = User.objects.create_user(username='driver2', password='x')
        other_man = DeliveryMan.objects.create(user=other_driver, store=self.store, name='王五', phone='13900000001')
        other_token = Token.objects.create(user=other_driver)
        self.auth(other_token)
        response = self.client.post(f'/api/water-delivery/orders/{order.pk}/start/', {}, format='json')
        self.assertEqual(response.status_code, 404)

    def test_pickup_code_generated_and_verified(self):
        self.auth(self.customer_token)
        response = self.client.post('/api/water-delivery/orders/', {
            'store': self.store.pk, 'product': self.product.pk, 'total_buckets': 1,
            'delivery_type': 1, 'total_amount': '30.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        order = DeliveryOrder.objects.get(pk=response.data['id'])
        self.assertEqual(len(order.pickup_code), 6)

        self.auth(self.staff_token)
        response = self.client.post(
            f'/api/water-delivery/orders/{order.pk}/verify/',
            {'ticket_account': self.account.pk, 'verify_type': 1, 'verify_code': order.pickup_code},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryStatus.VERIFIED)