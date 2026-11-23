from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from datetime import date
from decimal import Decimal

from products.models import Product
from store.models import Store
from water_delivery.models import DeliveryMan

from . import bucket_services, services
from .models import (
    BucketCredit,
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseCompany,
    BucketState,
    LeaseBillingStatus,
    TicketAccount,
)

User = get_user_model()


class WaterApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='x')
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.user_token = Token.objects.create(user=self.user)
        self.staff_token = Token.objects.create(user=self.staff)
        self.product = Product.objects.create(
            title='17L 桶装水', content='test', created_by=self.staff,
        )

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_my_summary_requires_auth(self):
        response = self.client.get('/api/water/my/summary/')
        self.assertEqual(response.status_code, 401)

        self.auth(self.user_token)
        response = self.client.get('/api/water/my/summary/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('accounts', response.data)

    def test_customer_only_sees_own_accounts(self):
        other = User.objects.create_user(username='other', password='x')
        services.buy_ticket(self.user, self.product, 5, order_id=1)
        services.buy_ticket(other, self.product, 9, order_id=2)

        self.auth(self.user_token)
        response = self.client.get('/api/water/ticket-accounts/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['remaining_buckets'], 5)

    def test_admin_adjust_and_non_admin_forbidden(self):
        services.buy_ticket(self.user, self.product, 5, order_id=1)
        account = TicketAccount.objects.get(user=self.user, product=self.product)

        self.auth(self.user_token)
        url = f'/api/water/ticket-accounts/{account.pk}/adjust/'
        response = self.client.post(url, {'change_buckets': 2}, format='json')
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post(url, {'change_buckets': 2}, format='json')
        self.assertEqual(response.status_code, 201)
        account.refresh_from_db()
        self.assertEqual(account.remaining_buckets, 7)

    def test_bucket_register_transition_and_logs(self):
        company = BucketLeaseCompany.objects.create(company_name='租赁公司A')
        self.auth(self.staff_token)
        response = self.client.post(
            f'/api/water/lease-companies/{company.pk}/register_batch/',
            {'count': 2}, format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['created'], 2)

        response = self.client.get('/api/water/buckets/')
        self.assertEqual(response.status_code, 200)
        bucket = response.data['results'][0]
        url = f"/api/water/buckets/{bucket['id']}/transition/"
        response = self.client.post(
            url, {'to_state': BucketState.FACTORY_STOCK, 'event': '工厂验收'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['bucket']['current_state'], BucketState.FACTORY_STOCK)

        response = self.client.get(f"/api/water/buckets/{bucket['id']}/logs/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['to_state'], BucketState.FACTORY_STOCK)

    def test_bucket_transition_rejects_invalid_state(self):
        company = BucketLeaseCompany.objects.create(company_name='租赁公司B')
        self.auth(self.staff_token)
        self.client.post(
            f'/api/water/lease-companies/{company.pk}/register_batch/',
            {'count': 1}, format='json',
        )
        bucket = self.client.get('/api/water/buckets/').data['results'][0]
        response = self.client.post(
            f"/api/water/buckets/{bucket['id']}/transition/",
            {'to_state': BucketState.WITH_CUSTOMER, 'event': 'skip'}, format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_region_list(self):
        self.auth(self.user_token)
        response = self.client.get('/api/regions/')
        self.assertEqual(response.status_code, 200)

class WaterOperationApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ops-customer', password='x')
        self.other = User.objects.create_user(username='ops-other', password='x')
        self.staff = User.objects.create_user(username='ops-admin', password='x', is_staff=True)
        self.driver = User.objects.create_user(username='ops-driver', password='x')
        self.user_token = Token.objects.create(user=self.user)
        self.other_token = Token.objects.create(user=self.other)
        self.staff_token = Token.objects.create(user=self.staff)
        self.driver_token = Token.objects.create(user=self.driver)
        self.product = Product.objects.create(
            title='17L 桶装水', content='test', created_by=self.staff,
        )
        self.store = Store.objects.create(
            name='回收门店', code='S-RETURN', phone='13800000000',
            province='广东省', city='深圳市', district='南山区', address='科技园1号',
        )
        DeliveryMan.objects.create(
            user=self.driver, store=self.store, name='回收员', phone='13900000000',
        )
        self.company = BucketLeaseCompany.objects.create(company_name='循环桶公司')

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def _bucket_at_customer(self):
        bucket = bucket_services.register_bucket_batch(self.company, count=1)[0]
        for state in (
            BucketState.FACTORY_STOCK, BucketState.IN_TRANSIT,
            BucketState.STORE_STOCK, BucketState.WITH_CUSTOMER,
        ):
            bucket, _ = bucket_services.transition_bucket(
                bucket, state, 'test',
                customer=self.user if state == BucketState.WITH_CUSTOMER else None,
            )
        return bucket

    def test_deposit_refund_admin_only(self):
        services.record_deposit_payment(
            self.user, count=2, amount=Decimal('60.00'),
        )
        url = '/api/water/deposits/refund/'
        self.auth(self.user_token)
        response = self.client.post(
            url, {'user': self.user.pk, 'count': 1, 'amount': '30.00'}, format='json',
        )
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post(
            url, {'user': self.user.pk, 'count': 1, 'amount': '30.00'}, format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['balance']['remaining'], 1)

    def test_credit_grant_reserve_release(self):
        self.auth(self.user_token)
        response = self.client.post(
            '/api/water/credits/grant/',
            {'user': self.user.pk, 'count': 5}, format='json',
        )
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post(
            '/api/water/credits/grant/',
            {'user': self.user.pk, 'product': self.product.pk, 'count': 5},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        pool_id = response.data['id']

        response = self.client.post(
            f'/api/water/credits/{pool_id}/reserve/', {'count': 3}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['reserved'], 3)
        response = self.client.post(
            f'/api/water/credits/{pool_id}/release/', {'count': 2}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['released'], 2)
        pool = BucketCredit.objects.get(pk=pool_id)
        self.assertEqual(pool.credit_used, 1)

    def test_scan_bucket_permissions(self):
        bucket = self._bucket_at_customer()
        self.auth(self.user_token)
        response = self.client.get('/api/water/buckets/scan/', {'code': bucket.bucket_code})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['bucket_no'], bucket.bucket_no)

        self.auth(self.other_token)
        response = self.client.get('/api/water/buckets/scan/', {'code': bucket.bucket_code})
        self.assertEqual(response.status_code, 404)

        self.auth(self.staff_token)
        response = self.client.get('/api/water/buckets/scan/', {'code': 'UNKNOWN'})
        self.assertEqual(response.status_code, 404)

    def test_return_empty_by_driver_refunds_deposit(self):
        bucket = self._bucket_at_customer()
        services.record_deposit_payment(
            self.user, count=1, amount=Decimal('30.00'),
        )
        self.auth(self.driver_token)
        response = self.client.post(
            '/api/water/buckets/return_empty/',
            {'bucket_nos': [bucket.bucket_no], 'store': self.store.pk},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['refund_count'], 1)
        self.assertEqual(response.data['deposit_balance']['remaining'], 0)
        bucket.refresh_from_db()
        self.assertEqual(bucket.current_state, BucketState.STORE_EMPTY)
        self.assertEqual(bucket.store, self.store)

    def test_return_empty_rejects_plain_customer(self):
        bucket = self._bucket_at_customer()
        self.auth(self.user_token)
        response = self.client.post(
            '/api/water/buckets/return_empty/',
            {'bucket_nos': [bucket.bucket_no]}, format='json',
        )
        self.assertEqual(response.status_code, 403)

    def test_lease_billing_status_actions(self):
        contract = bucket_services.register_bucket_batch(
            self.company, count=1,
        )
        billing = bucket_services.generate_lease_billing(
            self.company.contracts.first() or self._make_contract(),
            date.today(), date.today(),
        )
        self.auth(self.user_token)
        response = self.client.post(f'/api/water/lease-billings/{billing.pk}/confirm/')
        self.assertEqual(response.status_code, 403)

        self.auth(self.staff_token)
        response = self.client.post(f'/api/water/lease-billings/{billing.pk}/confirm/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LeaseBillingStatus.CONFIRMED)
        response = self.client.post(f'/api/water/lease-billings/{billing.pk}/mark_paid/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], LeaseBillingStatus.PAID)
        response = self.client.post(f'/api/water/lease-billings/{billing.pk}/void/')
        self.assertEqual(response.status_code, 400)

    def _make_contract(self):
        from .models import BucketLeaseContract
        return BucketLeaseContract.objects.create(
            contract_no='API-C001', lease_company=self.company, bucket_count=1,
            unit_price_daily=Decimal('0.50'), start_date=date.today(), status=1,
        )
