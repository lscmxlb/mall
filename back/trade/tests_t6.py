"""M6-6 大宗交易 T6：地磅模拟联调（队列适配器 / 健康检查 / 三入口）。"""
from decimal import Decimal

from django.test import override_settings
from rest_framework.test import APIClient

from common_doc.integrations import (
    IntegrationError,
    WeighbridgeAdapter,
    get_weighbridge_adapter,
)

from . import services
from .models import DeliveryOrder, WeighTicket, WeighbridgeDevice
from .simulators import simulator
from .tests_t2 import TradeT2Base


class SimulatorAdapterTest(TradeT2Base):
    def setUp(self):
        simulator.clear()

    def tearDown(self):
        simulator.clear()

    def test_registered_and_conforms_to_protocol(self):
        adapter = get_weighbridge_adapter('simulator')
        self.assertIs(adapter, simulator)
        self.assertIsInstance(adapter, WeighbridgeAdapter)

    def test_push_then_read_full_ticket(self):
        pushed = simulator.push(
            device_code='SIM01', gross_weight='1200', tare_weight='200',
        )
        self.assertTrue(pushed.ticket_no.startswith('SIM-SIM01-'))
        self.assertEqual(pushed.net_weight, Decimal('1000'))
        snapshot = simulator.read_ticket(device_code='SIM01')
        self.assertEqual(snapshot.ticket_no, pushed.ticket_no)
        self.assertEqual(snapshot.gross_weight, Decimal('1200'))
        self.assertEqual(simulator.queued_for('SIM01'), 0)
        with self.assertRaisesMessage(IntegrationError, '队列为空'):
            simulator.read_ticket(device_code='SIM01')

    def test_partial_push_supports_two_stage_weighing(self):
        simulator.push(device_code='SIM01', gross_weight='900')
        first = simulator.read_ticket(device_code='SIM01')
        self.assertEqual(first.gross_weight, Decimal('900'))
        self.assertIsNone(first.tare_weight)
        simulator.push(device_code='SIM01', tare_weight='100')
        second = simulator.read_ticket(device_code='SIM01')
        self.assertIsNone(second.gross_weight)
        self.assertEqual(second.tare_weight, Decimal('100'))

    def test_push_validates_weights(self):
        with self.assertRaisesMessage(ValueError, '不能同时为空'):
            simulator.push(device_code='SIM01')
        with self.assertRaisesMessage(ValueError, '毛重必须大于 0'):
            simulator.push(device_code='SIM01', gross_weight='0', tare_weight='0')
        with self.assertRaisesMessage(ValueError, '皮重不能为负'):
            simulator.push(device_code='SIM01', gross_weight='100', tare_weight='-1')
        with self.assertRaisesMessage(ValueError, '净重必须大于 0'):
            simulator.push(device_code='SIM01', gross_weight='100', tare_weight='100')
        with self.assertRaisesMessage(ValueError, '必须是数字'):
            simulator.push(device_code='SIM01', gross_weight='abc')

    def test_read_by_ticket_no_and_health(self):
        simulator.push(device_code='SIM01', gross_weight='1000', tare_weight='100',
                       ticket_no='T-A')
        simulator.push(device_code='SIM01', gross_weight='1100', tare_weight='100',
                       ticket_no='T-B')
        snapshot = simulator.read_ticket(device_code='SIM01', ticket_no='T-B')
        self.assertEqual(snapshot.ticket_no, 'T-B')
        health = simulator.health()
        self.assertEqual(health['adapter'], 'simulator')
        self.assertEqual(health['queued'], 1)
        self.assertEqual(health['pushed'], 2)
        self.assertEqual(health['read'], 1)
        self.assertEqual(health['devices']['SIM01']['queued'], 1)
        self.assertEqual(health['recent'][-1]['action'], 'read')
        simulator.clear()
        self.assertEqual(simulator.health()['queued'], 0)
        self.assertEqual(simulator.queued_for('SIM01'), 0)


class SimulatorHealthApiTest(TradeT2Base):
    def setUp(self):
        simulator.clear()
        self.client = APIClient()

    def tearDown(self):
        simulator.clear()

    def auth(self, token=None):
        token = token or self.admin_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_health_requires_permission(self):
        self.assertEqual(self.client.get('/api/trade/weighbridge/health/').status_code, 401)
        self.auth(self.plain_token)
        response = self.client.get('/api/trade/weighbridge/health/')
        self.assertEqual(response.status_code, 403)

    def test_health_reports_adapters_and_devices(self):
        WeighbridgeDevice.objects.filter(pk=self.device.pk).update(
            adapter_code='simulator', is_active=False,
        )
        self.auth()
        response = self.client.get('/api/trade/weighbridge/health/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'ok')
        self.assertIn('default', response.data['adapters'])
        self.assertIn('simulator', response.data['adapters'])
        self.assertEqual(response.data['simulator']['adapter'], 'simulator')
        row = next(d for d in response.data['devices'] if d['code'] == 'WB01')
        self.assertEqual(row['adapter_code'], 'simulator')
        self.assertTrue(row['adapter_available'])
        self.assertFalse(row['is_active'])
        self.assertEqual(row['queued'], 0)


@override_settings(TRADE_WEIGH_SIMULATOR_ENABLED=True)
class SimulatorSimulateApiTest(TradeT2Base):
    def setUp(self):
        simulator.clear()
        WeighbridgeDevice.objects.filter(pk=self.device.pk).update(
            adapter_code='simulator',
        )
        self.device.refresh_from_db()
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def tearDown(self):
        simulator.clear()

    def simulate(self, **payload):
        return self.client.post(
            '/api/trade/weighbridge/simulate/', payload, format='json',
        )

    @override_settings(TRADE_WEIGH_SIMULATOR_ENABLED=False)
    def test_simulate_disabled_returns_403(self):
        order = self.make_order()
        response = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, gross_weight='1000',
        )
        self.assertEqual(response.status_code, 403)

    def test_simulate_requires_permission(self):
        order = self.make_order()
        self.client.credentials()
        response = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, gross_weight='1000',
        )
        self.assertEqual(response.status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        response = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, gross_weight='1000',
        )
        self.assertEqual(response.status_code, 403)

    def test_simulate_validation(self):
        order = self.make_order()
        self.assertEqual(self.simulate(device_code='WB01').status_code, 400)
        self.assertEqual(
            self.simulate(device_code='WB01', gross_weight='1000').status_code, 400,
        )
        self.assertEqual(
            self.simulate(device_code='WB01', mode='callback',
                          gross_weight='1000').status_code, 400,
        )
        self.assertEqual(self.simulate(
            device_code='NOPE', delivery_order_id=order.pk, gross_weight='1000',
        ).status_code, 404)
        self.assertEqual(self.simulate(
            device_code='WB01', delivery_order_id=999999, gross_weight='1000',
        ).status_code, 400)

    def test_poll_two_stage_weighing(self):
        order = self.make_order()
        first = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, mode='poll',
            gross_weight='1000',
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data['mode'], 'poll')
        self.assertEqual(first.data['ticket']['status'], WeighTicket.Status.WEIGHED_IN)
        self.assertEqual(first.data['ticket']['source'], WeighTicket.Source.DEVICE)
        self.assertEqual(first.data['health']['queued'], 0)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryOrder.Status.WEIGHING_IN)

        second = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, mode='poll',
            tare_weight='200',
        )
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(second.data['ticket']['status'], WeighTicket.Status.WEIGHED_OUT)
        self.assertEqual(second.data['ticket']['net_weight'], '800.0000')
        order.refresh_from_db()
        self.assertEqual(order.actual_qty, Decimal('800.0000'))
        self.assertEqual(order.status, DeliveryOrder.Status.WEIGHING_OUT)
        self.assertEqual(second.data['health']['pushed'], 2)

    def test_callback_by_plate(self):
        order = self.make_order()
        self.make_transport(order)
        response = self.simulate(
            device_code='WB01', mode='callback', plate_no='冀B12345',
            gross_weight='1200',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['ticket']['delivery_order'], order.pk)
        self.assertEqual(response.data['ticket']['status'], WeighTicket.Status.WEIGHED_IN)

    def test_manual_entry(self):
        order = self.make_order()
        response = self.simulate(
            device_code='WB01', delivery_order_id=order.pk, mode='manual',
            gross_weight='900', tare_weight='100',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['ticket']['status'], WeighTicket.Status.WEIGHED_OUT)
        self.assertEqual(response.data['ticket']['source'], WeighTicket.Source.MANUAL)
        self.assertEqual(response.data['ticket']['net_weight'], '800.0000')
        self.assertEqual(response.data['health']['pushed'], 0)
