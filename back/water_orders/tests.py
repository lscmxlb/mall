from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from distribution.models import BrokerageLog, BrokerageRule, SpreadRelation
from orders.models import MallOrder, Order, OrderItem
from orders.services import pay_order, refund_order
from products.models import Product, Sku
from regions.models import Region
from store.models import Store
from stored_card.models import CardStatus, StoredCard, StoredCardFace
from water.models import BucketDeposit, TicketAccount, TicketLog, TicketType, WaterProductConfig
from water_delivery.models import DeliveryOrder, DeliveryStatus, DeliveryType
from water_split.models import (
    AmountMode, SplitAccount, SplitOrder, SplitOrderStatus, SplitRule, SplitRuleItem,
)
from water_split.services import create_split_order

from . import services
from .models import WaterOrderDetail

User = get_user_model()


class WaterOrderFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='buyer', password='pass12345',
        )
        cls.spreader = User.objects.create_user(
            username='spreader', password='pass12345',
        )
        cls.other = User.objects.create_user(
            username='other', password='pass12345',
        )
        from orders.models import Channel

        cls.channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
        cls.product = Product.objects.create(title='18.9L 桶装水')
        cls.sku = Sku.objects.create(product=cls.product, price=Decimal('300.00'))
        WaterProductConfig.objects.create(
            product=cls.product, buy_count=10, give_buckets=2, total_buckets=12,
            expire_days=365,
        )
        cls.face = StoredCardFace.objects.create(
            name='300元储值卡', face_value=Decimal('300.00'),
            sale_price=Decimal('300.00'), product=cls.product,
        )
        cls.store = Store.objects.create(
            name='城东水站', code='ST-EAST', phone='057100000001',
            province='浙江省', city='杭州市', district='西湖区',
            address='文三路 1 号',
        )
        cls.region = Region.objects.create(
            name='杭州', code='HZ', cities=['杭州市'], is_default=True,
            default_store=cls.store,
        )
        cls.rule = SplitRule.objects.create(rule_name='杭州默认', product=cls.product)
        cls.account = SplitAccount.objects.create(
            account_type=1, account_name='平台', withdraw_fee_rate=Decimal('0'),
        )
        SplitRuleItem.objects.create(
            rule=cls.rule, account=cls.account, fund_pool_code='water_fee',
            amount_mode=AmountMode.PERCENT, amount_value=Decimal('100.0000'),
        )
        SpreadRelation.objects.create(user=cls.user, spreader=cls.spreader)
        BrokerageRule.objects.create(
            division_uid=0, target_type=2, target_id=cls.spreader.pk,
            brokerage_per_bucket=Decimal('1.00'),
        )

    def _create_order(self):
        order = Order.objects.create(
            user=self.user,
            channel=self.channel,
            order_number='SO-TEST-0001',
            total_amount=Decimal('300.00'),
            final_amount=Decimal('300.00'),
            payment_method='wechat',
        )
        OrderItem.objects.create(
            order=order, product=self.product, sku=self.sku, quantity=1,
            unit_price=Decimal('300.00'), total_price=Decimal('300.00'),
            sku_code=self.sku.code, product_name=self.product.title,
        )
        MallOrder.objects.create(
            order=order, receiver_name='张三', receiver_phone='13800000001',
            province='浙江省', city='杭州市', district='西湖区', detail='文一西路 8 号',
        )
        return order

    def _prepare(self, order):
        return services.prepare_water_order(
            order,
            product=self.product,
            store=self.store,
            delivery_type=DeliveryType.PICKUP,
            total_buckets=12,
            prepaid_buckets=2,
            deposit_count=1,
            deposit_amount=Decimal('30.00'),
            delivery_fee=Decimal('5.00'),
            stored_card_face=self.face,
            address_name='张三',
            address_phone='13800000001',
            city='杭州市',
            address_detail='文一西路 8 号',
        )

    def test_prepare_detail_infers_buckets_and_receiver(self):
        order = self._create_order()
        detail, created = services.prepare_water_order(order, product=self.product)
        self.assertTrue(created)
        self.assertEqual(detail.total_buckets, 12)
        self.assertEqual(detail.address_name, '张三')
        self.assertEqual(detail.city, '杭州市')
        self.assertEqual(detail.store, self.store)
        self.assertEqual(detail.created_by, None)

    def test_paid_order_credits_tickets_and_creates_delivery(self):
        order = self._create_order()
        self._prepare(order)
        pay_order(order)

        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.total_buckets, 12)
        self.assertEqual(account.remaining_buckets, 12)
        logs = TicketLog.objects.filter(account=account, order_id=order.pk)
        self.assertEqual(logs.get(type=TicketType.BUY).change_buckets, 10)
        self.assertEqual(logs.get(type=TicketType.GIFT).change_buckets, 2)

        detail = WaterOrderDetail.objects.get(order=order)
        delivery = DeliveryOrder.objects.get(pk=detail.delivery_order_id)
        self.assertEqual(delivery.status, DeliveryStatus.PENDING)
        self.assertEqual(detail.delivery_order, delivery)
        self.assertTrue(delivery.pickup_code)
        self.assertEqual(delivery.store, self.store)
        self.assertEqual(delivery.region, self.region)
        self.assertEqual(delivery.total_buckets, 12)

        card = StoredCard.objects.get(pay_order_id=order.pk)
        self.assertEqual(card.status, CardStatus.PENDING)
        self.assertEqual(card.face_value, Decimal('300.00'))
        self.assertTrue(BucketDeposit.objects.filter(user=self.user, order_id=order.pk).exists())

        log = BrokerageLog.objects.get(user=self.spreader, source_type='order', source_id=order.pk)
        self.assertEqual(log.number, Decimal('10.00'))

    def test_handle_paid_is_idempotent(self):
        order = self._create_order()
        self._prepare(order)
        pay_order(order)
        services.handle_order_paid(order)

        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.total_buckets, 12)
        self.assertEqual(TicketLog.objects.filter(order_id=order.pk).count(), 2)
        self.assertEqual(DeliveryOrder.objects.filter(order=order).count(), 1)
        self.assertEqual(StoredCard.objects.filter(pay_order_id=order.pk).count(), 1)
        self.assertEqual(BucketDeposit.objects.filter(order_id=order.pk).count(), 1)
        self.assertEqual(
            BrokerageLog.objects.filter(
                user=self.spreader, source_type='order', source_id=order.pk,
            ).count(),
            1,
        )

    def test_refund_reverses_tickets_delivery_card_split_and_commission(self):
        order = self._create_order()
        self._prepare(order)
        pay_order(order)
        split, _ = create_split_order(
            order=order, total_amount=Decimal('300.00'),
            pool_amounts={'water_fee': Decimal('300.00')}, rule=self.rule, region=self.region,
        )

        refund_order(order, reason='用户申请退款')

        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.remaining_buckets, 0)
        self.assertEqual(
            TicketLog.objects.filter(order_id=order.pk, type=TicketType.REFUND).count(), 2,
        )
        detail = WaterOrderDetail.objects.get(order=order)
        detail.delivery_order.refresh_from_db()
        self.assertEqual(detail.delivery_order.status, DeliveryStatus.CANCELLED)
        self.assertEqual(StoredCard.objects.get(pay_order_id=order.pk).status, CardStatus.VOID)
        split.refresh_from_db()
        self.assertEqual(split.status, SplitOrderStatus.REFUNDED)
        self.assertEqual(
            BrokerageLog.objects.filter(
                user=self.spreader, log_type=4, source_id=order.pk,
            ).count(),
            1,
        )

    def test_refund_is_idempotent_for_split(self):
        order = self._create_order()
        self._prepare(order)
        pay_order(order)
        split, _ = create_split_order(
            order=order, total_amount=Decimal('300.00'),
            pool_amounts={'water_fee': Decimal('300.00')}, rule=self.rule, region=self.region,
        )
        refund_order(order)
        services.handle_order_refunded(order)
        split.refresh_from_db()
        self.assertEqual(split.status, SplitOrderStatus.REFUNDED)
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.remaining_buckets, 0)

    def test_cancel_pending_order_cancels_delivery(self):
        order = self._create_order()
        self._prepare(order)
        pay_order(order)
        refund_order(order)
        services.handle_order_cancelled(order)
        delivery = DeliveryOrder.objects.get(order=order)
        self.assertEqual(delivery.status, DeliveryStatus.CANCELLED)

    def test_prepare_requires_owner_and_pending_status(self):
        order = self._create_order()
        with self.assertRaises(ValueError):
            services.prepare_water_order(order, actor=self.other, product=self.product)
        order.status = 'confirmed'
        order.save(update_fields=['status'])
        with self.assertRaises(ValueError):
            services.prepare_water_order(order, actor=self.user, product=self.product)

    def test_prepare_rejects_foreign_product(self):
        order = self._create_order()
        other_product = Product.objects.create(title='矿泉水')
        with self.assertRaises(ValueError):
            services.prepare_water_order(order, product=other_product)