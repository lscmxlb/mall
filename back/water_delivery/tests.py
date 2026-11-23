from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from products.models import Product
from store.models import Store
from water import services as water_services
from water import bucket_services
from water.models import BucketInstance, BucketLeaseCompany, BucketState, TicketAccount

from . import services
from .models import (
    DeliveryFloorFee,
    DeliveryMan,
    DeliveryOrder,
    DeliveryStatus,
    DeliveryType,
    LogisticsCompany,
    TicketVerify,
    Vehicle,
    VehicleBucketReturn,
    VehicleIncomeLog,
    VehicleInventory,
)

User = get_user_model()


class DeliveryTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='x')
        self.staff = User.objects.create_user(username='admin', password='x', is_staff=True)
        self.man_user = User.objects.create_user(username='driver', password='x')
        self.product = Product.objects.create(title='17L 桶装水', content='test', created_by=self.staff)
        self.store = Store.objects.create(
            name='测试门店', code='S001', phone='13800000000',
            province='广东省', city='深圳市', district='南山区', address='科技园1号',
        )
        self.man = DeliveryMan.objects.create(user=self.man_user, store=self.store, name='张三', phone='13900000000')
        self.company = LogisticsCompany.objects.create(company_name='快跑车队', phone='13700000000', store=self.store)
        self.vehicle = Vehicle.objects.create(
            company=self.company, store=self.store, plate_no='粤B12345',
            current_driver=self.man,
        )
        water_services.buy_ticket(self.user, self.product, 10, order_id=1, amount=100)
        self.account = TicketAccount.objects.get(user=self.user, product=self.product)

    def make_order(self, **kwargs):
        defaults = {
            'order_sn': 'WD202611230001', 'user': self.user, 'store': self.store,
            'product': self.product, 'product_name': self.product.title,
            'total_buckets': 3, 'delivery_type': DeliveryType.HOME,
            'address_name': '李四', 'address_phone': '13600000000',
            'lat': Decimal('22.540000'), 'lng': Decimal('113.930000'),
            'total_amount': Decimal('90.00'),
        }
        defaults.update(kwargs)
        return DeliveryOrder.objects.create(**defaults)


class DeliveryFlowTests(DeliveryTestBase):
    def test_assign_deliver_verify_deducts_ticket(self):
        order = self.make_order()
        order = services.assign_order(order, delivery_man=self.man)
        self.assertEqual(order.status, DeliveryStatus.ASSIGNED)

        order = services.start_delivery(order)
        self.assertEqual(order.status, DeliveryStatus.DELIVERING)

        order = services.mark_delivered(
            order, gps_lat=Decimal('22.540100'), gps_lng=Decimal('113.930100'),
            proof_photo=['proof.jpg'],
        )
        self.assertEqual(order.status, DeliveryStatus.DELIVERED)
        self.assertFalse(order.is_location_abnormal)

        record, created = services.verify_order(
            order, operator=self.staff, ticket_account=self.account,
        )
        self.assertTrue(created)
        self.assertEqual(record.verify_buckets, 3)
        self.account.refresh_from_db()
        self.assertEqual(self.account.remaining_buckets, 7)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryStatus.VERIFIED)
        self.assertEqual(TicketVerify.objects.filter(delivery_order=order).count(), 1)
        self.man.refresh_from_db()
        self.assertEqual(self.man.total_deliveries, 1)

        _, created = services.verify_order(order, operator=self.staff, ticket_account=self.account)
        self.assertFalse(created)
        self.account.refresh_from_db()
        self.assertEqual(self.account.remaining_buckets, 7)

    def test_verify_requires_delivered(self):
        order = self.make_order()
        services.assign_order(order, delivery_man=self.man)
        with self.assertRaises(ValueError):
            services.verify_order(order, operator=self.staff, ticket_account=self.account)

    def test_gps_abnormal_detected(self):
        order = self.make_order()
        services.assign_order(order, delivery_man=self.man)
        services.start_delivery(order)
        order = services.mark_delivered(
            order, gps_lat=Decimal('23.000000'), gps_lng=Decimal('114.000000'),
        )
        self.assertTrue(order.is_location_abnormal)

    def test_verify_binds_bucket_instances_to_customer(self):
        company = BucketLeaseCompany.objects.create(company_name='循环桶租赁')
        buckets = bucket_services.register_bucket_batch(company, count=3)
        for bucket in buckets:
            for state in (
                BucketState.FACTORY_STOCK, BucketState.IN_TRANSIT, BucketState.STORE_STOCK,
            ):
                bucket, _ = bucket_services.transition_bucket(bucket, state, 'test')

        order = self.make_order()
        services.assign_order(order, delivery_man=self.man)
        services.start_delivery(order)
        services.mark_delivered(order)
        services.verify_order(
            order, operator=self.man_user, ticket_account=self.account,
            bucket_nos=[bucket.bucket_no for bucket in buckets],
        )
        for bucket in buckets:
            bucket.refresh_from_db()
            self.assertEqual(bucket.current_state, BucketState.WITH_CUSTOMER)
            self.assertEqual(bucket.customer, self.user)
            self.assertEqual(bucket.store, self.store)
            self.assertEqual(bucket.lifecycle_logs.filter(event='配送核销').count(), 1)

    def test_verify_rolls_back_ticket_when_bucket_invalid(self):
        company = BucketLeaseCompany.objects.create(company_name='循环桶租赁B')
        bucket = bucket_services.register_bucket_batch(company, count=1)[0]
        order = self.make_order()
        services.assign_order(order, delivery_man=self.man)
        services.start_delivery(order)
        services.mark_delivered(order)
        with self.assertRaises(ValueError):
            services.verify_order(
                order, operator=self.man_user, ticket_account=self.account,
                bucket_nos=[bucket.bucket_no],
            )
        self.account.refresh_from_db()
        self.assertEqual(self.account.remaining_buckets, 10)
        bucket.refresh_from_db()
        self.assertEqual(bucket.current_state, BucketState.LEASED_IN)

    def test_floor_fee_idempotent_and_pay(self):
        order = self.make_order()
        services.assign_order(order, delivery_man=self.man)
        fee, created = services.create_floor_fee(
            order, floor=6, has_elevator=False, unit_fee=Decimal('2.00'),
        )
        self.assertTrue(created)
        self.assertEqual(fee.fee_amount, Decimal('6.00'))
        fee2, created2 = services.create_floor_fee(
            order, floor=6, has_elevator=False, unit_fee=Decimal('2.00'),
        )
        self.assertFalse(created2)
        self.assertEqual(fee2.pk, fee.pk)

        fee, paid = services.pay_floor_fee(fee, pay_order_id='PAY001')
        self.assertTrue(paid)
        self.assertEqual(fee.status, DeliveryFloorFee.Status.PAID)
        _, paid = services.pay_floor_fee(fee)
        self.assertFalse(paid)


class VehicleInventoryTests(DeliveryTestBase):
    def test_inventory_in_out_and_return(self):
        row = services.adjust_vehicle_inventory(
            self.vehicle, 0, empty_delta=5, product_name='空桶',
        )
        self.assertEqual(row.empty_current, 5)
        with self.assertRaises(ValueError):
            services.adjust_vehicle_inventory(self.vehicle, 0, empty_delta=-6)

        return_record = services.submit_vehicle_bucket_return(self.vehicle, quantity=3)
        self.assertEqual(return_record.status, VehicleBucketReturn.Status.SUBMITTED)
        return_record = services.confirm_vehicle_bucket_return(return_record, approve=True)
        self.assertEqual(return_record.status, VehicleBucketReturn.Status.CONFIRMED)
        row.refresh_from_db()
        self.assertEqual(row.empty_current, 2)

    def test_vehicle_income_on_verify(self):
        order = self.make_order(assign_type=2, vehicle=self.vehicle, delivery_man=self.man)
        services.assign_order(order, vehicle=self.vehicle)
        services.start_delivery(order)
        services.mark_delivered(order)
        services.verify_order(order, operator=self.staff, ticket_account=self.account)
        self.assertEqual(
            VehicleIncomeLog.objects.filter(ref_type='delivery_order', ref_id=order.pk).count(), 2,
        )
        total = sum(log.amount for log in VehicleIncomeLog.objects.filter(ref_id=order.pk))
        self.assertEqual(total, (self.vehicle.vehicle_delivery_fee + self.vehicle.vehicle_subsidy) * 3)

    def test_consume_vehicle_stock(self):
        services.adjust_vehicle_inventory(self.vehicle, self.product.pk, stock_delta=10)
        order = self.make_order(assign_type=2, vehicle=self.vehicle, delivery_man=self.man)
        services.assign_order(order, vehicle=self.vehicle)
        services.start_delivery(order)
        services.mark_delivered(order)
        services.verify_order(
            order, operator=self.staff, ticket_account=self.account,
            consume_vehicle_stock=True,
        )
        row = VehicleInventory.objects.get(vehicle=self.vehicle, product_key=self.product.pk)
        self.assertEqual(row.current_stock, 7)
        self.assertEqual(row.empty_current, 3)