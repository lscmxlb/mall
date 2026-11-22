"""M6-3 大宗交易 T3：质检标准/质检单、结算单、运费结算与开票应收。"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APIClient

from accounting.models import Invoice, Journal
from common_doc.doc_status import DocStatus
from finance.models import Payable, Receivable
from partners.models import BusinessPartner

from . import services
from .models import (
    DeliveryOrder,
    FreightSettlement,
    QualityInspection,
    QualityStandard,
    Settlement,
    TransportOrder,
)
from .tests_t2 import TradeT2Base


class TradeT3Base(TradeT2Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.standard = services.create_quality_standard(
            name='动力煤质检标准', version='1.0',
            indicators=[
                {'code': 'ash', 'name': '灰分', 'unit': '%', 'min': '5', 'max': '12',
                 'target': '8', 'direction': 'lower', 'penalty_rate': '5',
                 'bonus_rate': '2'},
            ],
            sku=cls.sku, operator=cls.admin,
        )

    def signed_order(self, planned_qty=Decimal('100'), gross='1000', tare='200',
                     contract=None, with_transport=False, rate=Decimal('10')):
        """建单并签收；需要运费时在签收前建派车单（签收后不能再派车）。"""
        order = self.make_order(planned_qty=planned_qty, contract=contract)
        transport = self.make_transport(order, rate=rate) if with_transport else None
        self.weigh_out(order, gross=gross, tare=tare)
        services.apply_delivery_action(order, 'sign', operator=self.admin)
        order.refresh_from_db()
        return (order, transport) if with_transport else order

    def advance_transport(self, transport):
        for action in ('load', 'depart', 'deliver'):
            transport = services.apply_transport_action(transport, action)
        return transport

    def confirmed_inspection(self, order, value='15', conclusion='pass'):
        inspection = services.create_quality_inspection(
            order, results=[{'code': 'ash', 'name': '灰分', 'value': value}],
            conclusion=conclusion, operator=self.admin,
        )
        return services.confirm_quality_inspection(inspection, operator=self.admin)


class QualityStandardTest(TradeT3Base):
    def test_create_normalizes_indicators_and_guards_duplicates(self):
        self.assertEqual(self.standard.name, '动力煤质检标准')
        indicator = self.standard.indicators[0]
        self.assertEqual(indicator['code'], 'ash')
        self.assertEqual(indicator['min'], '5')
        self.assertEqual(indicator['penalty_rate'], '5')
        with self.assertRaisesMessage(ValueError, '已存在'):
            services.create_quality_standard(
                name='动力煤质检标准', version='1.0',
                indicators=[], operator=self.admin,
            )

    def test_presets_expose_coal_and_grain_indicators(self):
        presets = services.list_quality_template_presets()
        self.assertEqual([p['key'] for p in presets], ['coal_power', 'agri_grain'])
        coal = services.get_quality_template_preset('coal_power')
        self.assertEqual(
            [row['code'] for row in coal['indicators']],
            ['qnet_ar', 'ash', 'sulfur', 'moisture'],
        )
        grain = services.get_quality_template_preset('agri_grain')
        self.assertEqual(
            [row['code'] for row in grain['indicators']],
            ['moisture', 'impurity', 'bulk_density'],
        )
        with self.assertRaisesMessage(ValueError, '未知的质检模板'):
            services.get_quality_template_preset('unknown')

    def test_create_standard_from_preset(self):
        standard = services.create_quality_standard_from_preset(
            'coal_power', version='2026.1', operator=self.admin,
        )
        self.assertEqual(standard.name, '动力煤（行业模板）')
        self.assertEqual(standard.version, '2026.1')
        self.assertEqual(len(standard.indicators), 4)
        ash = next(row for row in standard.indicators if row['code'] == 'ash')
        self.assertEqual(ash['direction'], 'lower')
        self.assertEqual(ash['penalty_rate'], '3')
        self.assertIn('行业常用区间', standard.note)
        grain = services.create_quality_standard_from_preset(
            'agri_grain', operator=self.admin,
        )
        self.assertEqual(len(grain.indicators), 3)
        self.assertNotEqual(grain.pk, standard.pk)

    def test_validate_rejects_bad_indicator(self):
        with self.assertRaisesMessage(ValueError, '方向'):
            services.validate_quality_indicators([
                {'code': 'ash', 'direction': 'up'},
            ])
        with self.assertRaisesMessage(ValueError, '下限不能大于上限'):
            services.validate_quality_indicators([
                {'code': 'ash', 'min': '20', 'max': '10'},
            ])
        with self.assertRaisesMessage(ValueError, '重复'):
            services.validate_quality_indicators([
                {'code': 'ash'}, {'code': 'ash'},
            ])
        with self.assertRaisesMessage(ValueError, '0–100'):
            services.validate_quality_indicators([
                {'code': 'ash', 'penalty_rate': '120'},
            ])

    def test_update_and_delete_blocked_by_inspection(self):
        services.update_quality_standard(
            self.standard, note='年度版', is_active=True,
        )
        self.standard.refresh_from_db()
        self.assertEqual(self.standard.note, '年度版')
        order = self.signed_order()
        services.create_quality_inspection(order, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '不能删除'):
            services.delete_quality_standard(self.standard)


class QualityMathTest(TradeT3Base):
    def test_penalty_bonus_and_neutral(self):
        amount, detail = services.compute_quality_adjust(
            self.standard, [{'code': 'ash', 'value': '15'}], '800', '500',
        )
        self.assertEqual(amount, Decimal('-20000.0000'))
        self.assertEqual(detail[0]['rate'], '-5.000000')

        amount, detail = services.compute_quality_adjust(
            self.standard, [{'code': 'ash', 'value': '7'}], '800', '500',
        )
        self.assertEqual(amount, Decimal('8000.0000'))
        self.assertEqual(detail[0]['rate'], '2.000000')

        amount, detail = services.compute_quality_adjust(
            self.standard, [{'code': 'ash', 'value': '10'}], '800', '500',
        )
        self.assertEqual(amount, Decimal('0.0000'))

    def test_total_rate_is_clamped_at_minus_100(self):
        standard = services.create_quality_standard(
            name='双指标重罚', indicators=[
                {'code': 'a', 'min': '10', 'penalty_rate': '60'},
                {'code': 'b', 'min': '10', 'penalty_rate': '60'},
            ], operator=self.admin,
        )
        amount, _ = services.compute_quality_adjust(
            standard, [{'code': 'a', 'value': '1'}, {'code': 'b', 'value': '1'}],
            '100', '10',
        )
        self.assertEqual(amount, Decimal('-1000.0000'))


class QualityInspectionTest(TradeT3Base):
    def test_create_requires_weighed_out_order(self):
        order = self.make_order()
        with self.assertRaisesMessage(ValueError, '出场过磅'):
            services.create_quality_inspection(order, operator=self.admin)
        self.weigh_out(order)
        order.refresh_from_db()
        inspection = services.create_quality_inspection(
            order, results=[{'code': 'ash', 'value': '10'}], operator=self.admin,
        )
        self.assertTrue(inspection.inspection_no.startswith('QC'))
        self.assertEqual(inspection.standard_id, self.standard.id)
        self.assertEqual(inspection.status, QualityInspection.Status.TESTING)

    def test_confirm_computes_adjust_and_locks_document(self):
        order = self.signed_order()
        inspection = self.confirmed_inspection(order, '15')
        self.assertEqual(inspection.status, QualityInspection.Status.CONFIRMED)
        self.assertEqual(inspection.adjust_amount, Decimal('-20000.0000'))
        self.assertIsNotNone(inspection.inspected_at)
        self.assertEqual(inspection.inspector_id, self.admin.id)
        with self.assertRaisesMessage(ValueError, '不能修改'):
            services.update_quality_inspection(inspection, note='改')
        with self.assertRaisesMessage(ValueError, '不能重复确认'):
            services.confirm_quality_inspection(inspection)

    def test_confirm_reject_marks_rejected_and_blocks_settlement(self):
        order = self.signed_order()
        inspection = self.confirmed_inspection(order, '15', conclusion='reject')
        self.assertEqual(inspection.status, QualityInspection.Status.REJECTED)
        self.assertEqual(inspection.adjust_amount, Decimal('0'))
        with self.assertRaisesMessage(ValueError, '质检拒收'):
            services.create_settlement(self.contract, [order], operator=self.admin)


class SettlementTest(TradeT3Base):
    def test_create_computes_quality_freight_and_tolerance(self):
        order, transport = self.signed_order(with_transport=True, rate=Decimal('10'))
        self.assertEqual(transport.freight_amount, Decimal('1000.0000'))
        self.confirmed_inspection(order, '15')

        settlement = services.create_settlement(
            self.contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            other_adjust=Decimal('500'), operator=self.admin,
        )
        self.assertTrue(settlement.doc_no.startswith('TS'))
        self.assertEqual(settlement.status, Settlement.Status.DRAFT)
        self.assertEqual(settlement.doc_status, DocStatus.DRAFTED)
        self.assertEqual(settlement.qty, Decimal('800.0000'))
        self.assertEqual(settlement.avg_price, Decimal('500.000000'))
        self.assertEqual(settlement.amount, Decimal('400000.0000'))
        self.assertEqual(settlement.quality_adjust, Decimal('-20000.0000'))
        self.assertEqual(settlement.freight_adjust, Decimal('1000.0000'))
        self.assertEqual(settlement.other_adjust, Decimal('500.0000'))
        self.assertEqual(settlement.final_amount, Decimal('381500.0000'))
        self.assertTrue(settlement.over_tolerance)
        line = settlement.lines.get()
        self.assertEqual(line.qty, Decimal('800.0000'))
        self.assertEqual(line.quality_adjust, Decimal('-20000.0000'))
        self.assertEqual(line.delivery_order_id, order.id)

    def test_create_validations(self):
        order = self.signed_order(planned_qty=Decimal('50'))
        unsigned = self.make_order(planned_qty=Decimal('50'))
        with self.assertRaisesMessage(ValueError, '请选择'):
            services.create_settlement(self.contract, [], operator=self.admin)
        with self.assertRaisesMessage(ValueError, '尚未签收'):
            services.create_settlement(self.contract, [unsigned], operator=self.admin)
        services.create_settlement(self.contract, [order], period='2026-11',
                                   operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已在其他结算单中'):
            services.create_settlement(self.contract, [order], period='2026-12',
                                       operator=self.admin)

    def test_duplicate_period_rejected(self):
        first = self.signed_order(planned_qty=Decimal('50'))
        second = self.signed_order(planned_qty=Decimal('50'))
        services.create_settlement(self.contract, [first], period='2026-11',
                                   operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已有结算单'):
            services.create_settlement(self.contract, [second], period='2026-11',
                                       operator=self.admin)

    def test_update_only_draft_and_recomputes_final(self):
        order = self.signed_order()
        settlement = services.create_settlement(
            self.contract, [order], period='2026-11', operator=self.admin,
        )
        services.update_settlement(settlement, other_adjust=Decimal('100'), note='补贴')
        settlement.refresh_from_db()
        self.assertEqual(settlement.final_amount, Decimal('400100.0000'))
        services.confirm_settlement(settlement)
        with self.assertRaisesMessage(ValueError, '草稿'):
            services.update_settlement(settlement, other_adjust=Decimal('1'))

    def test_confirm_invoice_receive_close_flow(self):
        order, _transport = self.signed_order(with_transport=True, rate=Decimal('10'))
        self.confirmed_inspection(order, '15')
        settlement = services.create_settlement(
            self.contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            other_adjust=Decimal('500'), operator=self.admin,
        )
        settlement = services.confirm_settlement(settlement, operator=self.admin)
        self.assertEqual(settlement.status, Settlement.Status.CONFIRMED)
        self.assertEqual(settlement.doc_status, DocStatus.IN_PROGRESS)

        settlement = services.invoice_settlement(settlement, operator=self.admin)
        self.assertEqual(settlement.status, Settlement.Status.INVOICED)
        self.assertEqual(settlement.doc_status, DocStatus.COMPLETED)
        invoice = settlement.invoice
        self.assertIsNotNone(invoice)
        self.assertEqual(invoice.direction, Invoice.Direction.SALES)
        self.assertEqual(invoice.doc_status, DocStatus.COMPLETED)
        # 发票合计 = 结算最终金额（质量调整、运费与其它调整摊入行单价）
        self.assertEqual(invoice.total_amount, Decimal('381500.00'))
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.assertEqual(receivable.amount, Decimal('381500.00'))
        self.assertEqual(receivable.partner_id, self.customer.id)
        order.refresh_from_db()
        self.assertEqual(order.status, DeliveryOrder.Status.SETTLED)

        settlement = services.mark_settlement_received(settlement)
        self.assertEqual(settlement.status, Settlement.Status.RECEIVED)
        settlement = services.close_settlement(settlement)
        self.assertEqual(settlement.status, Settlement.Status.CLOSED)
        self.assertEqual(settlement.doc_status, DocStatus.CLOSED)

    def test_action_guards(self):
        order = self.signed_order()
        settlement = services.create_settlement(
            self.contract, [order], period='2026-11', operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已确认'):
            services.invoice_settlement(settlement)
        with self.assertRaisesMessage(ValueError, '已开票'):
            services.mark_settlement_received(settlement)
        with self.assertRaisesMessage(ValueError, '已收款'):
            services.close_settlement(settlement)
        services.confirm_settlement(settlement)
        settlement = services.void_settlement(settlement)
        self.assertEqual(settlement.status, Settlement.Status.VOIDED)
        self.assertEqual(settlement.doc_status, DocStatus.VOIDED)
        with self.assertRaisesMessage(ValueError, '已作废'):
            services.void_settlement(settlement)


class FreightSettlementTest(TradeT3Base):
    def test_create_confirm_pay_flow_creates_payable(self):
        order, transport = self.signed_order(
            with_transport=True, rate=Decimal('10'),
        )
        transport = self.advance_transport(transport)
        settlement = services.create_freight_settlement(
            self.carrier, [transport], period='2026-11',
            doc_date=date(2026, 11, 20), operator=self.admin,
        )
        self.assertTrue(settlement.doc_no.startswith('FS'))
        self.assertEqual(settlement.amount, Decimal('1000.0000'))
        self.assertEqual(settlement.transport_orders.count(), 1)

        settlement = services.confirm_freight_settlement(settlement)
        self.assertEqual(settlement.status, FreightSettlement.Status.CONFIRMED)
        payable = Payable._base_manager.get(pk=settlement.payable_id)
        self.assertEqual(payable.amount, Decimal('1000.00'))
        self.assertEqual(payable.partner_id, self.carrier.id)
        self.assertEqual(payable.due_date, date(2026, 12, 20))
        transport.refresh_from_db()
        self.assertEqual(transport.status, TransportOrder.Status.SETTLED)

        settlement = services.pay_freight_settlement(settlement)
        self.assertEqual(settlement.status, FreightSettlement.Status.PAID)
        with self.assertRaisesMessage(ValueError, '已支付'):
            services.void_freight_settlement(settlement)

    def test_void_restores_transport_and_removes_payable(self):
        order, transport = self.signed_order(with_transport=True)
        transport = self.advance_transport(transport)
        settlement = services.create_freight_settlement(
            self.carrier, [transport], period='2026-11', operator=self.admin,
        )
        settlement = services.confirm_freight_settlement(settlement)
        payable_id = settlement.payable_id
        settlement = services.void_freight_settlement(settlement)
        self.assertEqual(settlement.status, FreightSettlement.Status.VOIDED)
        self.assertFalse(Payable._base_manager.filter(pk=payable_id).exists())
        transport.refresh_from_db()
        self.assertEqual(transport.status, TransportOrder.Status.DELIVERED)

    def test_create_validations(self):
        order, transport = self.signed_order(
            planned_qty=Decimal('50'), with_transport=True,
        )
        with self.assertRaisesMessage(ValueError, '尚未送达'):
            services.create_freight_settlement(
                self.carrier, [transport], period='2026-11', operator=self.admin,
            )
        transport = self.advance_transport(transport)
        other = BusinessPartner.objects.create(
            name='承运商B', type=BusinessPartner.Type.SUPPLIER,
        )
        with self.assertRaisesMessage(ValueError, '不属于承运商'):
            services.create_freight_settlement(
                other, [transport], period='2026-11', operator=self.admin,
            )
        zero_order, zero = self.signed_order(
            planned_qty=Decimal('50'), with_transport=True, rate=Decimal('0'),
        )
        zero = self.advance_transport(zero)
        with self.assertRaisesMessage(ValueError, '大于 0'):
            services.create_freight_settlement(
                self.carrier, [zero], period='2026-10', operator=self.admin,
            )

    def test_active_double_billing_and_period_guard(self):
        _first, transport1 = self.signed_order(
            planned_qty=Decimal('50'), with_transport=True,
        )
        _second, transport2 = self.signed_order(
            planned_qty=Decimal('50'), with_transport=True,
        )
        transport1 = self.advance_transport(transport1)
        transport2 = self.advance_transport(transport2)
        settlement = services.create_freight_settlement(
            self.carrier, [transport1], period='2026-11', operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已在其他运费结算中'):
            services.create_freight_settlement(
                self.carrier, [transport1], period='2026-12', operator=self.admin,
            )
        services.confirm_freight_settlement(settlement)
        with self.assertRaisesMessage(ValueError, '已在其他运费结算中'):
            services.create_freight_settlement(
                self.carrier, [transport1], period='2026-12', operator=self.admin,
            )
        with self.assertRaisesMessage(ValueError, '已有运费结算单'):
            services.create_freight_settlement(
                self.carrier, [transport2], period='2026-11', operator=self.admin,
            )


class FreightTaxTest(TradeT3Base):
    def make_freight(self, period='2026-11', rate=Decimal('10'), **kwargs):
        _order, transport = self.signed_order(
            planned_qty=Decimal('100'), with_transport=True, rate=rate,
        )
        transport = self.advance_transport(transport)
        return services.create_freight_settlement(
            self.carrier, [transport], period=period,
            doc_date=date(2026, 11, 20), operator=self.admin, **kwargs,
        )

    def test_split_inclusive_exclusive_and_zero_rate(self):
        self.assertEqual(
            services.split_freight_tax('1000', '9', True),
            (Decimal('917.4312'), Decimal('82.5688'), Decimal('1000.0000')),
        )
        self.assertEqual(
            services.split_freight_tax('1000', '9', False),
            (Decimal('1000.0000'), Decimal('90.0000'), Decimal('1090.0000')),
        )
        self.assertEqual(
            services.split_freight_tax('1000', '0', True),
            (Decimal('1000.0000'), Decimal('0'), Decimal('1000.0000')),
        )
        with self.assertRaisesMessage(ValueError, '不能为负'):
            services.split_freight_tax('-1', '9', True)
        with self.assertRaisesMessage(ValueError, '0–100'):
            services.split_freight_tax('100', '101', True)

    def test_confirm_posts_net_input_tax_and_gross_payable(self):
        settlement = self.make_freight()
        self.assertEqual(settlement.amount, Decimal('1000.0000'))
        self.assertEqual(settlement.net_amount, Decimal('917.4312'))
        self.assertEqual(settlement.tax_amount, Decimal('82.5688'))
        self.assertEqual(settlement.tax_rate, Decimal('9.0000'))
        self.assertTrue(settlement.is_tax_inclusive)
        settlement = services.confirm_freight_settlement(
            settlement, operator=self.admin,
        )
        journal = Journal._base_manager.get(pk=settlement.journal_id)
        self.assertEqual(journal.description, f'[运费] 大宗运费结算 {settlement.doc_no}（承运商A）')
        lines = list(journal.lines.select_related('account').order_by('line_no'))
        self.assertEqual([line.account.code for line in lines],
                         ['6403', '22210101', '220201'])
        self.assertEqual(lines[0].debit, Decimal('917.43'))
        self.assertEqual(lines[1].debit, Decimal('82.57'))
        self.assertEqual(lines[2].credit, Decimal('1000.00'))
        payable = Payable._base_manager.get(pk=settlement.payable_id)
        self.assertEqual(payable.amount, Decimal('1000.00'))

    def test_exclusive_rate_creates_tax_on_top(self):
        settlement = self.make_freight(
            tax_rate=Decimal('13'), is_tax_inclusive=False,
        )
        self.assertEqual(settlement.net_amount, Decimal('1000.0000'))
        self.assertEqual(settlement.tax_amount, Decimal('130.0000'))
        self.assertEqual(settlement.amount, Decimal('1130.0000'))
        settlement = services.confirm_freight_settlement(settlement)
        payable = Payable._base_manager.get(pk=settlement.payable_id)
        self.assertEqual(payable.amount, Decimal('1130.00'))

    def test_zero_rate_posts_two_lines(self):
        settlement = self.make_freight(tax_rate=Decimal('0'))
        self.assertEqual(settlement.tax_amount, Decimal('0'))
        settlement = services.confirm_freight_settlement(settlement)
        journal = Journal._base_manager.get(pk=settlement.journal_id)
        self.assertEqual(journal.lines.count(), 2)
        self.assertEqual(
            journal.lines.filter(account__code='22210101').count(), 0,
        )

    def test_void_reverses_freight_journal(self):
        settlement = self.make_freight()
        settlement = services.confirm_freight_settlement(settlement)
        journal = Journal._base_manager.get(pk=settlement.journal_id)
        payable_id = settlement.payable_id
        settlement = services.void_freight_settlement(settlement)
        self.assertEqual(settlement.status, FreightSettlement.Status.VOIDED)
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.REVERSED)
        self.assertFalse(Payable._base_manager.filter(pk=payable_id).exists())

    def test_record_carrier_invoice(self):
        settlement = self.make_freight()
        with self.assertRaisesMessage(ValueError, '已确认/已支付'):
            services.record_freight_invoice(settlement, invoice_no='YSD-1')
        settlement = services.confirm_freight_settlement(settlement)
        settlement = services.record_freight_invoice(
            settlement, invoice_no='YSD-2026-11', operator=self.admin,
        )
        self.assertEqual(settlement.carrier_invoice_no, 'YSD-2026-11')
        self.assertIsNotNone(settlement.invoice_received_at)
        with self.assertRaisesMessage(ValueError, '不能为空'):
            services.record_freight_invoice(settlement, invoice_no='   ')

        second_contract = self.make_contract()
        services.submit_contract(second_contract, operator=self.admin)
        _order2, transport2 = self.signed_order(
            planned_qty=Decimal('50'), contract=second_contract,
            with_transport=True,
        )
        transport2 = self.advance_transport(transport2)
        other = services.create_freight_settlement(
            self.carrier, [transport2], period='2026-12',
            doc_date=date(2026, 11, 20), operator=self.admin,
        )
        other = services.confirm_freight_settlement(other)
        with self.assertRaisesMessage(ValueError, '已被其他运费结算登记'):
            services.record_freight_invoice(other, invoice_no='YSD-2026-11')


class TradeT3ApiTest(TradeT3Base):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token=None):
        token = token or self.admin_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_endpoints_require_permission(self):
        for url in (
            '/api/trade/quality-standards/', '/api/trade/quality-inspections/',
            '/api/trade/settlements/', '/api/trade/freight-settlements/',
        ):
            self.assertEqual(self.client.get(url).status_code, 401, url)
        self.auth(self.plain_token)
        for url in (
            '/api/trade/quality-standards/', '/api/trade/quality-inspections/',
            '/api/trade/settlements/', '/api/trade/freight-settlements/',
        ):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_quality_preset_api(self):
        self.assertEqual(
            self.client.get('/api/trade/quality-standards/presets/').status_code,
            401,
        )
        self.auth()
        response = self.client.get('/api/trade/quality-standards/presets/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [row['key'] for row in response.data['results']],
            ['coal_power', 'agri_grain'],
        )
        created = self.client.post('/api/trade/quality-standards/from-preset/', {
            'preset_key': 'agri_grain', 'version': '2026.1',
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['name'], '农产品（谷物模板）')
        self.assertEqual(len(created.data['indicators']), 3)
        self.assertEqual(created.data['version'], '2026.1')
        bad = self.client.post('/api/trade/quality-standards/from-preset/', {
            'preset_key': 'unknown',
        }, format='json')
        self.assertEqual(bad.status_code, 400, bad.data)

    def test_authenticated_list_views_work(self):
        """回归：T2 提货单列表曾因序列化器漏导入而在鉴权后 500。"""
        order = self.signed_order()
        self.auth()
        response = self.client.get('/api/trade/delivery-orders/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)

        response = self.client.get('/api/trade/quality-standards/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)

        response = self.client.post('/api/trade/quality-inspections/', {
            'delivery_order_id': order.pk,
            'results': [{'code': 'ash', 'name': '灰分', 'value': '15'}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        inspection_id = response.data['id']
        self.assertEqual(response.data['status'], 'testing')

        response = self.client.get('/api/trade/quality-inspections/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)

        confirmed = self.client.post(
            f'/api/trade/quality-inspections/{inspection_id}/confirm/', {},
            format='json',
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertEqual(confirmed.data['status'], 'confirmed')
        self.assertEqual(confirmed.data['adjust_amount'], '-20000.0000')

    def test_meta_contains_t3_options(self):
        self.auth()
        response = self.client.get('/api/trade/meta/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['quality_standards'])
        self.assertTrue(response.data['quality_conclusions'])
        self.assertTrue(response.data['settlement_statuses'])
        self.assertTrue(response.data['freight_statuses'])

    def test_settlement_flow_via_api(self):
        order, _transport = self.signed_order(with_transport=True, rate=Decimal('10'))
        self.confirmed_inspection(order, '15')
        self.auth()
        created = self.client.post('/api/trade/settlements/', {
            'contract_id': self.contract.pk, 'delivery_order_ids': [order.pk],
            'period': '2026-11', 'doc_date': '2026-11-20', 'other_adjust': '500',
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        settlement_id = created.data['id']
        self.assertEqual(created.data['final_amount'], '381500.0000')
        self.assertEqual(len(created.data['lines']), 1)

        response = self.client.get(f'/api/trade/settlements/{settlement_id}/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['doc_no'], created.data['doc_no'])

        confirmed = self.client.post(
            f'/api/trade/settlements/{settlement_id}/confirm/',
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertEqual(confirmed.data['status'], 'confirmed')

        invoiced = self.client.post(
            f'/api/trade/settlements/{settlement_id}/invoice/',
        )
        self.assertEqual(invoiced.status_code, 200, invoiced.data)
        self.assertEqual(invoiced.data['status'], 'invoiced')
        self.assertTrue(invoiced.data['invoice_no'])

        received = self.client.post(
            f'/api/trade/settlements/{settlement_id}/receive/',
        )
        self.assertEqual(received.status_code, 200, received.data)
        closed = self.client.post(f'/api/trade/settlements/{settlement_id}/close/')
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data['status'], 'closed')

    def test_freight_settlement_flow_via_api(self):
        _order, transport = self.signed_order(with_transport=True)
        transport = self.advance_transport(transport)
        self.auth()
        created = self.client.post('/api/trade/freight-settlements/', {
            'carrier_id': self.carrier.pk,
            'transport_order_ids': [transport.pk], 'period': '2026-11',
            'tax_rate': '9', 'is_tax_inclusive': True,
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        settlement_id = created.data['id']
        self.assertEqual(created.data['amount'], '1000.0000')
        self.assertEqual(created.data['net_amount'], '917.4312')
        self.assertEqual(created.data['tax_amount'], '82.5688')
        self.assertEqual(created.data['transport_order_nos'], [transport.doc_no])

        confirmed = self.client.post(
            f'/api/trade/freight-settlements/{settlement_id}/confirm/',
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertEqual(confirmed.data['status'], 'confirmed')
        self.assertTrue(confirmed.data['payable_code'])
        self.assertTrue(confirmed.data['journal_no'])

        invoiced = self.client.post(
            f'/api/trade/freight-settlements/{settlement_id}/invoice/',
            {'invoice_no': 'YSD-API-01'}, format='json',
        )
        self.assertEqual(invoiced.status_code, 200, invoiced.data)
        self.assertEqual(invoiced.data['carrier_invoice_no'], 'YSD-API-01')
        self.assertTrue(invoiced.data['invoice_received_at'])

        paid = self.client.post(
            f'/api/trade/freight-settlements/{settlement_id}/pay/',
        )
        self.assertEqual(paid.status_code, 200, paid.data)
        self.assertEqual(paid.data['status'], 'paid')