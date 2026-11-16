"""M3 大宗交易预留接口测试（BULK_TRADE_SPEC §7 R4/R5/R7）。"""
from decimal import Decimal

from django.test import SimpleTestCase

from common_doc import doc_types, integrations, reservations


class DocTypeReservationTest(SimpleTestCase):
    def test_trade_doc_types(self):
        self.assertTrue(doc_types.is_trade_doc_type('trade_contract'))
        self.assertTrue(doc_types.is_trade_doc_type('weigh_ticket'))
        self.assertFalse(doc_types.is_trade_doc_type('inout'))
        self.assertEqual(len(doc_types.TRADE_DOC_TYPES), 4)


class NamespaceReservationTest(SimpleTestCase):
    def test_permission_prefix(self):
        self.assertTrue(reservations.is_trade_permission('trade:contract:view'))
        self.assertFalse(reservations.is_trade_permission('purchase:order:view'))

    def test_menu_segment(self):
        self.assertTrue(reservations.is_trade_menu_id(6000))
        self.assertTrue(reservations.is_trade_menu_id(6999))
        self.assertFalse(reservations.is_trade_menu_id(5999))
        self.assertFalse(reservations.is_trade_menu_id(7000))

    def test_number_prefixes(self):
        self.assertEqual(
            set(reservations.TRADE_NUMBER_PREFIXES.values()),
            {'TC', 'TD', 'WT', 'TS', 'AU'},
        )


class IntegrationRegistryTest(SimpleTestCase):
    def test_noop_implements_protocols(self):
        self.assertIsInstance(
            integrations.get_weighbridge_adapter(), integrations.WeighbridgeAdapter,
        )
        self.assertIsInstance(
            integrations.get_freight_calculator(), integrations.FreightCalculator,
        )
        self.assertIsInstance(
            integrations.get_quality_policy(), integrations.QualityPolicy,
        )
        self.assertIsInstance(
            integrations.get_price_index_provider(), integrations.PriceIndexProvider,
        )

    def test_noop_behaviour(self):
        with self.assertRaises(integrations.IntegrationError):
            integrations.get_weighbridge_adapter().read_ticket(device_code='WB-1')
        with self.assertRaises(integrations.IntegrationError):
            integrations.get_price_index_provider().get_index(
                'CCI', on_date='2026-11-16',
            )
        self.assertEqual(
            integrations.get_freight_calculator().calculate(qty=Decimal('10')), Decimal('0'),
        )
        verdict = integrations.get_quality_policy().evaluate(
            qty=Decimal('1'), unit_price=Decimal('100'),
        )
        self.assertEqual(verdict.adjustment_amount, Decimal('0'))

    def test_custom_registration_and_lookup(self):
        class FixedFreight:
            def calculate(self, *, qty, distance_km=Decimal('0'), **kwargs):
                return Decimal(qty) * Decimal('12')

        code = 'test-fixed'
        integrations.register_freight_calculator(code, FixedFreight())
        self.addCleanup(integrations.FREIGHT_CALCULATORS.pop, code, None)
        calculator = integrations.get_freight_calculator(code)
        self.assertEqual(
            calculator.calculate(qty=Decimal('2'), distance_km=Decimal('100')),
            Decimal('24'),
        )

    def test_invalid_registration_rejected(self):
        with self.assertRaises(ValueError):
            integrations.register_weighbridge_adapter('', object())
        with self.assertRaises(TypeError):
            integrations.register_weighbridge_adapter('bad', object())
        with self.assertRaises(integrations.IntegrationError):
            integrations.get_freight_calculator('missing')


class WeighTicketTest(SimpleTestCase):
    def test_net_weight(self):
        ticket = integrations.WeighTicket(
            device_code='WB-1', gross_weight=Decimal('32.500'),
            tare_weight=Decimal('12.500'),
        )
        self.assertEqual(ticket.net_weight, Decimal('20.000'))

    def test_negative_net_rejected(self):
        ticket = integrations.WeighTicket(
            device_code='WB-1', gross_weight=Decimal('10'), tare_weight=Decimal('12'),
        )
        with self.assertRaises(integrations.IntegrationError):
            _ = ticket.net_weight
