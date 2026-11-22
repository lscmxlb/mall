"""M6-2 大宗交易 T2：提货计划/提货单、派车、磅单与地磅回调。"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import override_settings
from rest_framework.test import APIClient

from common_doc.doc_status import DocStatus
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku
from warehouse.models import InOut, Warehouse

from . import services
from .models import (
    DeliveryOrder,
    DeliveryPlan,
    Driver,
    TransportOrder,
    Vehicle,
    WeighbridgeDevice,
    WeighTicket,
)
from .tests import SIGN_DATE, TradeBase


class TradeT2Base(TradeBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.product.allow_negative_stock = True
        cls.product.save(update_fields=['allow_negative_stock'])
        cls.warehouse = Warehouse.objects.create(
            name='大宗一号库', code='BULK01', type='self', contact='张三',
            phone='13800000000', province='河北', city='唐山', district='曹妃甸',
            address='港口区 1 号',
        )
        cls.contract = services.create_contract(
            partner=cls.customer,
            contract_type='spot',
            sign_date=SIGN_DATE,
            currency=cls.cny,
            uom=cls.kg,
            lines=[{'sku': cls.sku, 'qty': Decimal('100'), 'uom': cls.kg,
                    'fixed_price': Decimal('500')}],
            operator=cls.admin,
        )
        services.submit_contract(cls.contract, operator=cls.admin)
        cls.contract.refresh_from_db()
        cls.carrier = BusinessPartner.objects.create(
            name='承运商A', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.vehicle = Vehicle.objects.create(
            carrier=cls.carrier, plate_no='冀B12345', max_load=Decimal('50'),
        )
        cls.driver = Driver.objects.create(
            carrier=cls.carrier, name='李四', phone='13900000000',
        )
        cls.device = WeighbridgeDevice.objects.create(
            code='WB01', name='1号地磅', warehouse=cls.warehouse,
        )

    def make_order(self, planned_qty=Decimal('100'), uom=None, plan=None,
                   transport_mode=None, contract=None):
        return services.create_delivery_order(
            contract or self.contract, sku=self.sku, warehouse=self.warehouse,
            planned_qty=planned_qty, uom=uom, plan=plan,
            transport_mode=transport_mode or self.contract.delivery_mode,
            operator=self.admin,
        )

    def make_transport(self, order, rate=Decimal('10')):
        return services.create_transport_order(
            order, carrier=self.carrier, vehicle=self.vehicle, driver=self.driver,
            freight_rate=rate, operator=self.admin,
        )

    def weigh_out(self, order, gross='1000', tare='200'):
        services.weigh_in(order, gross_weight=Decimal(gross), operator=self.admin)
        return services.weigh_out(order, tare_weight=Decimal(tare), operator=self.admin)


class DeliveryPlanTest(TradeT2Base):
    def test_create_confirm_and_cancel_plan(self):
        plan = services.create_delivery_plan(
            self.contract, period='2026-12', planned_qty=Decimal('60'),
            planned_date=date(2026, 12, 10), operator=self.admin,
        )
        self.assertEqual(plan.status, DeliveryPlan.Status.PLANNED)
        plan = services.confirm_delivery_plan(plan)
        self.assertEqual(plan.status, DeliveryPlan.Status.CONFIRMED)
        plan = services.cancel_delivery_plan(plan)
        self.assertEqual(plan.status, DeliveryPlan.Status.CANCELLED)

    def test_duplicate_period_rejected(self):
        services.create_delivery_plan(
            self.contract, period='2026-12', planned_qty=Decimal('10'),
            planned_date=date(2026, 12, 1), operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已有计划期'):
            services.create_delivery_plan(
                self.contract, period='2026-12', planned_qty=Decimal('10'),
                planned_date=date(2026, 12, 2), operator=self.admin,
            )

    def test_plan_total_cannot_exceed_contract_tolerance(self):
        services.create_delivery_plan(
            self.contract, period='2026-11', planned_qty=Decimal('60'),
            planned_date=date(2026, 11, 10), operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '计划总量超出'):
            services.create_delivery_plan(
                self.contract, period='2026-12', planned_qty=Decimal('50'),
                planned_date=date(2026, 12, 10), operator=self.admin,
            )

    def test_plan_requires_active_contract(self):
        draft = services.create_contract(
            partner=self.customer, contract_type='spot', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已生效/执行中'):
            services.create_delivery_plan(
                draft, period='2026-12', planned_qty=Decimal('5'),
                planned_date=date(2026, 12, 1), operator=self.admin,
            )

    def test_plan_edit_and_delete_only_planned(self):
        plan = services.create_delivery_plan(
            self.contract, period='2026-12', planned_qty=Decimal('20'),
            planned_date=date(2026, 12, 1), operator=self.admin,
        )
        services.update_delivery_plan(plan, planned_qty=Decimal('30'))
        plan.refresh_from_db()
        self.assertEqual(plan.planned_qty, Decimal('30.0000'))
        services.confirm_delivery_plan(plan)
        with self.assertRaisesMessage(ValueError, '已计划状态'):
            services.update_delivery_plan(plan, note='x')
        self.make_order(planned_qty=Decimal('10'), plan=plan)
        with self.assertRaisesMessage(ValueError, '不能删除'):
            services.delete_delivery_plan(plan)


class DeliveryOrderTest(TradeT2Base):
    def test_create_converts_base_qty_and_doc_no(self):
        order = self.make_order(uom=self.g, planned_qty=Decimal('2000'))
        self.assertTrue(order.doc_no.startswith('TD'))
        self.assertEqual(order.planned_qty_base, Decimal('2.0000'))
        self.assertEqual(order.status, DeliveryOrder.Status.PLANNED)
        self.assertEqual(order.doc_status, DocStatus.DRAFTED)

    def test_sku_must_exist_in_contract_lines(self):
        product = Product.objects.create(
            title='矿石', slug='bulk-ore', content='', status='published', uom=self.kg,
        )
        other_sku = ensure_default_sku(product, price='100.00')
        with self.assertRaisesMessage(ValueError, '不在合同'):
            services.create_delivery_order(
                self.contract, sku=other_sku, warehouse=self.warehouse,
                planned_qty=Decimal('10'), operator=self.admin,
            )

    def test_order_total_cannot_exceed_contract(self):
        self.make_order(planned_qty=Decimal('90'))
        with self.assertRaisesMessage(ValueError, '提货总量超出'):
            self.make_order(planned_qty=Decimal('20'))

    def test_min_qty_and_multiple_constraints(self):
        contract = services.create_contract(
            partner=self.customer, contract_type='spot', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            tolerance_pct=Decimal('10'), min_order_qty=Decimal('10'),
            order_multiple=Decimal('5'), operator=self.admin,
        )
        services.submit_contract(contract, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '最小提货量'):
            services.create_delivery_order(
                contract, sku=self.sku, warehouse=self.warehouse,
                planned_qty=Decimal('4'), operator=self.admin,
            )
        with self.assertRaisesMessage(ValueError, '整数倍'):
            services.create_delivery_order(
                contract, sku=self.sku, warehouse=self.warehouse,
                planned_qty=Decimal('12'), operator=self.admin,
            )
        with self.assertRaisesMessage(ValueError, '提货总量超出'):
            services.create_delivery_order(
                contract, sku=self.sku, warehouse=self.warehouse,
                planned_qty=Decimal('115'), operator=self.admin,
            )

    def test_update_and_delete_only_planned(self):
        order = self.make_order(planned_qty=Decimal('10'))
        services.update_delivery_order(order, planned_qty=Decimal('20'), note='改')
        order.refresh_from_db()
        self.assertEqual(order.planned_qty, Decimal('20.0000'))
        self.make_transport(order)
        services.apply_delivery_action(order, 'dispatch', operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已计划状态'):
            services.update_delivery_order(order, note='再改')
        with self.assertRaisesMessage(ValueError, '已计划状态'):
            services.delete_delivery_order(order)

    def test_dispatch_road_requires_transport_order(self):
        order = self.make_order()
        with self.assertRaisesMessage(ValueError, '请先创建派车单'):
            services.apply_delivery_action(order, 'dispatch', operator=self.admin)
        self.make_transport(order)
        order = services.apply_delivery_action(order, 'dispatch', operator=self.admin)
        self.assertEqual(order.status, DeliveryOrder.Status.DISPATCHED)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.status, 'executing')

    def test_pickup_can_dispatch_without_transport(self):
        order = self.make_order(transport_mode='pickup')
        order = services.apply_delivery_action(order, 'dispatch', operator=self.admin)
        self.assertEqual(order.status, DeliveryOrder.Status.DISPATCHED)


class WeighFlowTest(TradeT2Base):
    def test_weigh_in_and_out_updates_actual_qty(self):
        order = self.make_order()
        ticket = services.weigh_in(
            order, gross_weight=Decimal('1000'), operator=self.admin,
        )
        order.refresh_from_db()
        self.assertEqual(ticket.status, WeighTicket.Status.WEIGHED_IN)
        self.assertEqual(order.status, DeliveryOrder.Status.WEIGHING_IN)

        ticket = services.weigh_out(order, tare_weight=Decimal('200'), operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(ticket.status, WeighTicket.Status.WEIGHED_OUT)
        self.assertEqual(ticket.net_weight, Decimal('800.0000'))
        self.assertEqual(order.actual_qty, Decimal('800.0000'))
        self.assertEqual(order.qty_base, Decimal('800.0000'))
        self.assertEqual(order.status, DeliveryOrder.Status.WEIGHING_OUT)

    def test_weigh_out_requires_gross_first(self):
        order = self.make_order(transport_mode='pickup')
        services.apply_delivery_action(order, 'dispatch', operator=self.admin)
        with self.assertRaisesMessage(ValueError, '没有待出场的磅单'):
            services.weigh_out(order, tare_weight=Decimal('200'), operator=self.admin)

    def test_tare_cannot_exceed_gross(self):
        order = self.make_order()
        services.weigh_in(order, gross_weight=Decimal('500'), operator=self.admin)
        with self.assertRaisesMessage(ValueError, '皮重不能大于毛重'):
            services.weigh_out(order, tare_weight=Decimal('600'), operator=self.admin)

    def test_sign_issues_stock_and_completes(self):
        order = self.make_order()
        self.weigh_out(order)
        services.apply_delivery_action(order, 'sign', operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryOrder.Status.SIGNED)
        self.assertEqual(order.doc_status, DocStatus.COMPLETED)
        self.assertIsNotNone(order.signed_at)

        inout = InOut.objects.get(source_doc=f'trade_delivery:{order.doc_no}')
        self.assertEqual(inout.io_type, InOut.Type.SALES_ISSUE)
        self.assertEqual(inout.doc_status, DocStatus.COMPLETED)
        self.assertEqual(inout.lines.get().quantity, 800)
        self.assertFalse(
            order.weigh_tickets.exclude(status=WeighTicket.Status.CONFIRMED).exists()
        )

    def test_sign_requires_weighed_out_ticket(self):
        order = self.make_order()
        with self.assertRaisesMessage(ValueError, '完成出场过磅'):
            services.apply_delivery_action(order, 'sign', operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryOrder.Status.PLANNED)

    def test_sign_blocks_non_integer_base_qty(self):
        order = self.make_order(uom=self.g, planned_qty=Decimal('1500'))
        self.weigh_out(order, gross='1500', tare='0')
        order.refresh_from_db()
        self.assertEqual(order.qty_base, Decimal('1.5000'))
        with self.assertRaisesMessage(ValidationError, '必须为整数'):
            services.apply_delivery_action(order, 'sign', operator=self.admin)

    def test_close_after_sign(self):
        order = self.make_order()
        self.weigh_out(order)
        services.apply_delivery_action(order, 'sign', operator=self.admin)
        order = services.apply_delivery_action(order, 'close', operator=self.admin)
        self.assertEqual(order.status, DeliveryOrder.Status.CLOSED)
        self.assertEqual(order.doc_status, DocStatus.CLOSED)

    def test_cancel_voids_tickets_and_transports(self):
        order = self.make_order()
        transport = self.make_transport(order)
        services.weigh_in(order, gross_weight=Decimal('1000'), operator=self.admin)
        order = services.apply_delivery_action(order, 'cancel', operator=self.admin)
        order.refresh_from_db()
        transport.refresh_from_db()
        self.assertEqual(order.status, DeliveryOrder.Status.CANCELLED)
        self.assertEqual(order.doc_status, DocStatus.VOIDED)
        self.assertFalse(
            order.weigh_tickets.exclude(status=WeighTicket.Status.VOIDED).exists()
        )
        self.assertEqual(transport.status, TransportOrder.Status.CANCELLED)

    def test_plan_completes_when_signed_qty_reached(self):
        plan = services.create_delivery_plan(
            self.contract, period='2026-12', planned_qty=Decimal('80'),
            planned_date=date(2026, 12, 10), operator=self.admin,
        )
        order = self.make_order(planned_qty=Decimal('80'), plan=plan)
        self.weigh_out(order, gross='100', tare='20')
        services.apply_delivery_action(order, 'sign', operator=self.admin)
        plan.refresh_from_db()
        self.assertEqual(plan.status, DeliveryPlan.Status.COMPLETED)


class TransportOrderTest(TradeT2Base):
    def test_create_transport_calculates_freight(self):
        order = self.make_order()
        transport = self.make_transport(order, rate=Decimal('12.5'))
        self.assertTrue(transport.doc_no.startswith('TO'))
        self.assertEqual(transport.freight_amount, Decimal('1250.0000'))
        self.assertEqual(transport.status, TransportOrder.Status.DISPATCHED)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.status, 'active')

    def test_vehicle_and_driver_must_belong_to_carrier(self):
        order = self.make_order()
        other = BusinessPartner.objects.create(
            name='承运商B', type=BusinessPartner.Type.SUPPLIER,
        )
        with self.assertRaisesMessage(ValueError, '车辆不属于'):
            services.create_transport_order(
                order, carrier=other, vehicle=self.vehicle, driver=self.driver,
                freight_rate=Decimal('1'), operator=self.admin,
            )

    def test_inactive_vehicle_rejected(self):
        order = self.make_order()
        self.vehicle.status = Vehicle.Status.INACTIVE
        self.vehicle.save(update_fields=['status'])
        with self.assertRaisesMessage(ValueError, '车辆已停用'):
            self.make_transport(order)

    def test_transport_transitions(self):
        order = self.make_order()
        transport = self.make_transport(order)
        for action, expected in (
            ('load', TransportOrder.Status.LOADED),
            ('depart', TransportOrder.Status.IN_TRANSIT),
            ('deliver', TransportOrder.Status.DELIVERED),
            ('settle', TransportOrder.Status.SETTLED),
        ):
            transport = services.apply_transport_action(transport, action)
            self.assertEqual(transport.status, expected)
        self.assertIsNotNone(transport.settled_at)
        with self.assertRaisesMessage(ValueError, '不能执行'):
            services.apply_transport_action(transport, 'load')

    def test_cancel_transport(self):
        order = self.make_order()
        transport = self.make_transport(order)
        transport = services.apply_transport_action(transport, 'cancel')
        self.assertEqual(transport.status, TransportOrder.Status.CANCELLED)
        self.assertEqual(transport.doc_status, DocStatus.VOIDED)
        with self.assertRaisesMessage(ValueError, '不能取消'):
            services.apply_transport_action(transport, 'cancel')


class WeighTicketTest(TradeT2Base):
    def test_confirm_requires_weighed_out(self):
        order = self.make_order()
        ticket = services.weigh_in(order, gross_weight=Decimal('900'), operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已出场'):
            services.confirm_weigh_ticket(ticket)

    def test_confirm_weighed_out_ticket(self):
        order = self.make_order()
        ticket = self.weigh_out(order, gross='900', tare='100')
        ticket = services.confirm_weigh_ticket(ticket)
        self.assertEqual(ticket.status, WeighTicket.Status.CONFIRMED)

    def test_void_ticket_resets_order_weights(self):
        order = self.make_order()
        ticket = self.weigh_out(order, gross='900', tare='100')
        ticket = services.void_weigh_ticket(ticket)
        order.refresh_from_db()
        self.assertEqual(ticket.status, WeighTicket.Status.VOIDED)
        self.assertEqual(order.actual_qty, Decimal('0.0000'))
        self.assertEqual(order.qty_base, Decimal('0.0000'))
        self.assertEqual(order.status, DeliveryOrder.Status.DISPATCHED)

    def test_void_after_sign_rejected(self):
        order = self.make_order()
        ticket = self.weigh_out(order)
        services.apply_delivery_action(order, 'sign', operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已签收'):
            services.void_weigh_ticket(ticket)

    def test_device_callback_matches_plate(self):
        order = self.make_order()
        self.make_transport(order)
        ticket = services.ingest_weighbridge_callback(
            device=self.device, plate_no='冀B12345',
            gross_weight=Decimal('1200'), operator=self.admin,
        )
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, WeighTicket.Status.WEIGHED_IN)
        self.assertEqual(ticket.source, WeighTicket.Source.DEVICE)
        self.assertEqual(ticket.delivery_order_id, order.id)

    def test_callback_unknown_plate_raises(self):
        with self.assertRaisesMessage(ValueError, '未找到车牌'):
            services.ingest_weighbridge_callback(
                device=self.device, plate_no='冀X00000', gross_weight=Decimal('100'),
            )

    def test_poll_with_default_adapter_raises(self):
        order = self.make_order()
        with self.assertRaisesMessage(ValueError, '未接入地磅系统'):
            services.poll_weighbridge(self.device, delivery_order=order)


class TradeT2ApiTest(TradeT2Base):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token=None):
        token = token or self.admin_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_delivery_endpoints_require_permission(self):
        self.assertEqual(self.client.get('/api/trade/delivery-orders/').status_code, 401)
        self.auth(self.plain_token)
        self.assertEqual(self.client.get('/api/trade/delivery-orders/').status_code, 403)

    def test_meta_contains_t2_options(self):
        self.auth()
        response = self.client.get('/api/trade/meta/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['warehouses']), 1)
        self.assertTrue(response.data['delivery_statuses'])
        self.assertTrue(response.data['plan_statuses'])

    def test_full_delivery_flow_via_api(self):
        self.auth()
        plan = self.client.post('/api/trade/delivery-plans/', {
            'contract_id': self.contract.pk, 'period': '2026-12',
            'planned_qty': '100', 'planned_date': '2026-12-10',
        }, format='json')
        self.assertEqual(plan.status_code, 201, plan.data)
        plan_id = plan.data['id']

        order = self.client.post('/api/trade/delivery-orders/', {
            'contract_id': self.contract.pk, 'sku_id': self.sku.pk,
            'warehouse_id': self.warehouse.pk, 'planned_qty': '100',
            'plan_id': plan_id,
        }, format='json')
        self.assertEqual(order.status_code, 201, order.data)
        order_id = order.data['id']

        vehicle = self.client.post('/api/trade/vehicles/', {
            'carrier_id': self.carrier.pk, 'plate_no': '冀B88888',
        }, format='json')
        self.assertEqual(vehicle.status_code, 201, vehicle.data)
        driver = self.client.post('/api/trade/drivers/', {
            'carrier_id': self.carrier.pk, 'name': '王五',
        }, format='json')
        self.assertEqual(driver.status_code, 201, driver.data)

        transport = self.client.post('/api/trade/transport-orders/', {
            'delivery_order_id': order_id, 'carrier_id': self.carrier.pk,
            'vehicle_id': vehicle.data['id'], 'driver_id': driver.data['id'],
            'freight_rate': '10',
        }, format='json')
        self.assertEqual(transport.status_code, 201, transport.data)
        self.assertTrue(transport.data['doc_no'].startswith('TO'))

        dispatched = self.client.post(
            f'/api/trade/delivery-orders/{order_id}/dispatch/',
        )
        self.assertEqual(dispatched.status_code, 200, dispatched.data)
        self.assertEqual(dispatched.data['status'], 'dispatched')

        weighed_in = self.client.post(
            f'/api/trade/delivery-orders/{order_id}/weigh-in/',
            {'gross_weight': '1000'}, format='json',
        )
        self.assertEqual(weighed_in.status_code, 201, weighed_in.data)
        weighed_out = self.client.post(
            f'/api/trade/delivery-orders/{order_id}/weigh-out/',
            {'tare_weight': '200'}, format='json',
        )
        self.assertEqual(weighed_out.status_code, 200, weighed_out.data)
        self.assertEqual(weighed_out.data['net_weight'], '800.0000')

        signed = self.client.post(f'/api/trade/delivery-orders/{order_id}/sign/')
        self.assertEqual(signed.status_code, 200, signed.data)
        self.assertEqual(signed.data['status'], 'signed')
        self.assertTrue(InOut.objects.filter(
            source_doc=f"trade_delivery:{signed.data['doc_no']}",
        ).exists())

        closed = self.client.post(f'/api/trade/delivery-orders/{order_id}/close/')
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data['status'], 'closed')

    def test_transport_action_api(self):
        order = self.make_order()
        transport = self.make_transport(order)
        self.auth()
        loaded = self.client.post(
            f'/api/trade/transport-orders/{transport.pk}/load/',
        )
        self.assertEqual(loaded.status_code, 200, loaded.data)
        self.assertEqual(loaded.data['status'], 'loaded')

    def test_weigh_device_crud_api(self):
        self.auth()
        created = self.client.post('/api/trade/weigh-devices/', {
            'code': 'WB02', 'name': '2号地磅', 'warehouse_id': self.warehouse.pk,
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        duplicate = self.client.post('/api/trade/weigh-devices/', {
            'code': 'WB02', 'name': '重复',
        }, format='json')
        self.assertEqual(duplicate.status_code, 400)
        listing = self.client.get('/api/trade/weigh-devices/')
        self.assertEqual(listing.data['count'], 2)

    def test_weighbridge_callback_token_and_permission(self):
        order = self.make_order()
        self.make_transport(order)
        payload = {'device_code': 'WB01', 'plate_no': '冀B12345',
                   'gross_weight': '1500'}
        denied = self.client.post(
            '/api/trade/weighbridge/callback/', payload, format='json',
        )
        self.assertEqual(denied.status_code, 401)
        with override_settings(TRADE_WEIGH_CALLBACK_TOKEN='secret'):
            ok = self.client.post(
                '/api/trade/weighbridge/callback/', payload, format='json',
                HTTP_X_WEIGH_TOKEN='secret',
            )
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(ok.data['gross_weight'], '1500.0000')

    def test_weighbridge_poll_returns_400_without_adapter(self):
        order = self.make_order()
        self.auth()
        response = self.client.post('/api/trade/weighbridge/poll/', {
            'device_code': 'WB01', 'delivery_order_id': order.pk,
        }, format='json')
        self.assertEqual(response.status_code, 400)