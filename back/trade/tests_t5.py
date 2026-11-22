"""M6-5 大宗交易 T5：长协执行、指数采样口径、暂定价补差与经营报表。"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APIClient

from accounting.models import Invoice
from common_doc.doc_status import DocStatus
from finance.models import Receivable

from . import services
from .models import DeliveryPlan, PriceAdjustment, Settlement, TradeContract
from .tests import SIGN_DATE
from .tests_t3 import TradeT3Base


class SamplingBasisTest(TradeT3Base):
    def set_basis(self, basis):
        self.contract.sampling_basis = basis
        self.contract.save(update_fields=['sampling_basis'])
        return self.contract

    def quote(self, day, price):
        return services.upsert_quote(
            self.index, day, Decimal(price), status='confirmed',
        )

    def test_sampling_window_natural_month_and_validation(self):
        self.assertEqual(
            services.sampling_window(self.contract, period='2026-02'),
            (date(2026, 2, 1), date(2026, 2, 28)),
        )
        with self.assertRaisesMessage(ValueError, '格式'):
            services.sampling_window(self.contract, period='2026')
        with self.assertRaisesMessage(ValueError, '晚于'):
            services.sampling_window(
                self.contract, start=date(2026, 2, 2), end=date(2026, 2, 1),
            )
        with self.assertRaisesMessage(ValueError, '请提供结算期'):
            services.sampling_window(self.contract)

    def test_natural_and_workday_average(self):
        self.quote(date(2026, 11, 7), '100')   # 周六
        self.quote(date(2026, 11, 9), '200')   # 周一
        self.quote(date(2026, 11, 10), '300')  # 周二
        avg, count = services.sample_average_for(
            self.contract, self.index, date(2026, 11, 1), date(2026, 11, 30),
        )
        self.assertEqual(avg, Decimal('200.000000'))
        self.assertEqual(count, 3)

        self.set_basis(TradeContract.SamplingBasis.WORKDAY)
        avg, count = services.sample_average_for(
            self.contract, self.index, date(2026, 11, 1), date(2026, 11, 30),
        )
        self.assertEqual(avg, Decimal('250.000000'))
        self.assertEqual(count, 2)

        with self.assertRaisesMessage(ValueError, '无工作日行情'):
            services.sample_average_for(
                self.contract, self.index, date(2026, 10, 1), date(2026, 10, 31),
            )

    def test_delivery_basis_uses_delivery_dates(self):
        self.quote(date(2026, 11, 9), '200')
        self.quote(date(2026, 11, 10), '300')
        self.quote(date(2026, 11, 11), '400')
        self.set_basis(TradeContract.SamplingBasis.DELIVERY)

        order = services.create_delivery_order(
            self.contract, sku=self.sku, warehouse=self.warehouse,
            planned_qty=Decimal('10'), doc_date=date(2026, 11, 11),
            operator=self.admin,
        )
        self.weigh_out(order)
        services.apply_delivery_action(order, 'sign', operator=self.admin)

        avg, count = services.sample_average_for(
            self.contract, self.index, date(2026, 11, 1), date(2026, 11, 30),
        )
        self.assertEqual(avg, Decimal('400.000000'))
        self.assertEqual(count, 1)

        avg, count = services.sample_average_for(
            self.contract, self.index, date(2026, 11, 1), date(2026, 11, 30),
            delivery_dates=[date(2026, 11, 9)],
        )
        self.assertEqual(avg, Decimal('200.000000'))
        self.assertEqual(count, 1)

    def test_delivery_basis_without_orders_raises(self):
        self.quote(date(2026, 11, 9), '200')
        self.set_basis(TradeContract.SamplingBasis.DELIVERY)
        with self.assertRaisesMessage(ValueError, '没有提货记录'):
            services.sample_average_for(
                self.contract, self.index, date(2026, 11, 1), date(2026, 11, 30),
            )

    def test_sampling_preview_marks_applicable_lines(self):
        contract = services.create_contract(
            partner=self.customer, contract_type='spot', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            pricing_mode=TradeContract.PricingMode.PENDING,
            price_index=self.index,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        self.quote(date(2026, 11, 10), '550')
        self.quote(date(2026, 11, 20), '600')
        preview = services.sampling_preview(contract, period='2026-11')
        self.assertEqual(preview['sampling_basis'], 'natural')
        self.assertEqual(preview['window_start'], date(2026, 11, 1))
        row = preview['rows'][0]
        self.assertTrue(row['applicable'])
        self.assertEqual(row['index_code'], 'CCI5500')
        self.assertEqual(row['index_price'], Decimal('575.000000'))
        self.assertEqual(row['unit_price'], Decimal('575.000000'))
        self.assertEqual(row['quote_count'], 2)

        fixed = services.sampling_preview(self.contract, period='2026-11')
        self.assertFalse(fixed['rows'][0]['applicable'])


class LongTermPlanTest(TradeT3Base):
    def long_term_contract(self, qty='1200', valid_from=date(2026, 1, 1),
                           valid_to=date(2026, 6, 30)):
        contract = services.create_contract(
            partner=self.customer, contract_type='long_term',
            sign_date=SIGN_DATE, valid_from=valid_from, valid_to=valid_to,
            currency=self.cny, uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal(qty), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        return contract

    def test_generate_even_split_all_months(self):
        contract = self.long_term_contract()
        plans = services.generate_long_term_plans(contract, operator=self.admin)
        self.assertEqual(len(plans), 6)
        self.assertEqual(
            [plan.period for plan in plans],
            ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06'],
        )
        self.assertEqual(
            [plan.planned_qty for plan in plans], [Decimal('200.0000')] * 6,
        )
        self.assertEqual(plans[1].planned_date, date(2026, 2, 28))
        self.assertEqual(plans[0].status, DeliveryPlan.Status.PLANNED)
        self.assertEqual(services.plan_committed_qty(contract), Decimal('1200.0000'))

    def test_generate_skips_existing_months_and_splits_remaining(self):
        contract = self.long_term_contract()
        services.create_delivery_plan(
            contract, period='2026-02', planned_qty=Decimal('100'),
            planned_date=date(2026, 2, 20), operator=self.admin,
        )
        plans = services.generate_long_term_plans(
            contract, start_period='2026-01', end_period='2026-06',
            operator=self.admin,
        )
        self.assertEqual(
            [plan.period for plan in plans],
            ['2026-01', '2026-03', '2026-04', '2026-05', '2026-06'],
        )
        self.assertEqual(sum(plan.planned_qty for plan in plans), Decimal('1100.0000'))
        self.assertEqual(plans[0].planned_qty, Decimal('220.0000'))
        self.assertEqual(services.plan_committed_qty(contract), Decimal('1200.0000'))

    def test_generate_with_explicit_monthly_qty(self):
        contract = self.long_term_contract()
        plans = services.generate_long_term_plans(
            contract, start_period='2026-03', end_period='2026-05',
            monthly_qty=Decimal('150'), operator=self.admin,
        )
        self.assertEqual([plan.planned_qty for plan in plans], [Decimal('150.0000')] * 3)
        self.assertEqual(services.plan_committed_qty(contract), Decimal('450.0000'))

    def test_generate_guards(self):
        with self.assertRaisesMessage(ValueError, '年度长协'):
            services.generate_long_term_plans(self.contract, operator=self.admin)

        no_dates = services.create_contract(
            partner=self.customer, contract_type='long_term', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        services.submit_contract(no_dates, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '生效日期与失效日期'):
            services.generate_long_term_plans(no_dates, operator=self.admin)

        contract = self.long_term_contract()
        with self.assertRaisesMessage(ValueError, '格式'):
            services.generate_long_term_plans(
                contract, start_period='2026/01', end_period='2026-02',
                operator=self.admin,
            )
        services.generate_long_term_plans(
            contract, start_period='2026-01', end_period='2026-06',
            operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '均已有提货计划'):
            services.generate_long_term_plans(
                contract, start_period='2026-01', end_period='2026-06',
                operator=self.admin,
            )

    def test_contract_execution_summary_and_behind_warning(self):
        contract = self.long_term_contract(
            qty='1200', valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
        )
        services.create_delivery_plan(
            contract, period='2026-01', planned_qty=Decimal('400'),
            planned_date=date(2026, 1, 31), operator=self.admin,
        )
        self.signed_order(planned_qty=Decimal('100'), contract=contract)
        summary = services.contract_execution(contract)
        self.assertEqual(summary['delivered_qty'], Decimal('800.0000'))
        self.assertEqual(summary['planned_qty'], Decimal('400.0000'))
        self.assertEqual(summary['remaining_qty'], Decimal('400.0000'))
        self.assertEqual(summary['execution_pct'], 66.67)
        self.assertEqual(summary['planned_pct'], 33.33)
        self.assertEqual(summary['months_total'], 12)
        self.assertEqual(summary['months_elapsed'], 11)
        self.assertEqual(summary['expected_qty'], Decimal('1100.0000'))
        self.assertEqual(summary['gap_qty'], Decimal('-300.0000'))
        self.assertTrue(summary['behind'])

        spot = services.contract_execution(self.contract)
        self.assertIsNone(spot['months_total'])
        self.assertFalse(spot['behind'])


class PriceAdjustmentTest(TradeT3Base):
    def pending_contract(self):
        contract = services.create_contract(
            partner=self.customer, contract_type='spot', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            pricing_mode=TradeContract.PricingMode.PENDING,
            price_index=self.index,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        return contract

    def quote(self, day, price):
        return services.upsert_quote(
            self.index, day, Decimal(price), status='confirmed',
        )

    def invoiced_settlement(self):
        contract = self.pending_contract()
        order = self.signed_order(contract=contract)
        self.confirmed_inspection(order, '15')
        settlement = services.create_settlement(
            contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            operator=self.admin,
        )
        services.confirm_settlement(settlement)
        return services.invoice_settlement(settlement)

    def test_positive_difference_creates_supplemental_invoice(self):
        self.quote(date(2026, 11, 10), '550')
        self.quote(date(2026, 11, 20), '600')
        settlement = self.invoiced_settlement()
        self.assertEqual(settlement.final_amount, Decimal('380000.0000'))
        original_ar = Receivable.objects.get(sales_invoice=settlement.invoice)
        self.assertEqual(original_ar.amount, Decimal('380000.00'))

        adjustment = services.create_price_adjustment(
            settlement, doc_date=date(2026, 11, 22), note='指数补差',
            operator=self.admin,
        )
        self.assertTrue(adjustment.doc_no.startswith('PA'))
        self.assertEqual(adjustment.status, PriceAdjustment.Status.DRAFT)
        self.assertEqual(adjustment.doc_status, DocStatus.DRAFTED)
        self.assertEqual(adjustment.window_start, date(2026, 11, 1))
        self.assertEqual(adjustment.window_end, date(2026, 11, 30))
        self.assertEqual(adjustment.qty, Decimal('800.0000'))
        self.assertEqual(adjustment.provisional_price, Decimal('500.000000'))
        self.assertEqual(adjustment.final_price, Decimal('575.000000'))
        self.assertEqual(adjustment.amount, Decimal('57000.0000'))
        line = adjustment.lines.get()
        self.assertEqual(line.qty, Decimal('800.0000'))
        self.assertEqual(line.price_amount, Decimal('60000.0000'))
        self.assertEqual(line.quality_delta, Decimal('-3000.0000'))
        self.assertEqual(line.amount, Decimal('57000.0000'))

        services.update_price_adjustment(adjustment, note='11 月指数补差')
        adjustment = services.confirm_price_adjustment(adjustment, operator=self.admin)
        self.assertEqual(adjustment.status, PriceAdjustment.Status.CONFIRMED)
        self.assertEqual(adjustment.doc_status, DocStatus.IN_PROGRESS)

        adjustment = services.invoice_price_adjustment(
            adjustment, doc_date=date(2026, 11, 23), operator=self.admin,
        )
        self.assertEqual(adjustment.status, PriceAdjustment.Status.INVOICED)
        self.assertEqual(adjustment.doc_status, DocStatus.COMPLETED)
        invoice = adjustment.invoice
        self.assertIsNotNone(invoice)
        self.assertFalse(invoice.is_return)
        self.assertEqual(invoice.total_amount, Decimal('57000.00'))
        self.assertTrue(
            Receivable.objects.filter(sales_invoice=invoice, amount=Decimal('57000.00')).exists()
        )
        original_ar.refresh_from_db()
        self.assertEqual(original_ar.amount, Decimal('380000.00'))

        adjustment = services.close_price_adjustment(adjustment, operator=self.admin)
        self.assertEqual(adjustment.status, PriceAdjustment.Status.CLOSED)
        self.assertEqual(adjustment.doc_status, DocStatus.CLOSED)
        with self.assertRaisesMessage(ValueError, '只有已确认'):
            services.invoice_price_adjustment(adjustment)
        with self.assertRaisesMessage(ValueError, '已开票或已关闭'):
            services.void_price_adjustment(adjustment)
        with self.assertRaisesMessage(ValueError, '已生成补差单'):
            services.create_price_adjustment(settlement, operator=self.admin)

    def test_negative_difference_issues_red_letter_invoice(self):
        self.quote(date(2026, 11, 10), '450')
        settlement = self.invoiced_settlement()
        original_ar = Receivable.objects.get(sales_invoice=settlement.invoice)
        self.assertEqual(original_ar.amount, Decimal('380000.00'))

        adjustment = services.create_price_adjustment(
            settlement, doc_date=date(2026, 11, 22), operator=self.admin,
        )
        self.assertEqual(adjustment.final_price, Decimal('450.000000'))
        self.assertEqual(adjustment.amount, Decimal('-38000.0000'))
        line = adjustment.lines.get()
        self.assertEqual(line.price_amount, Decimal('-40000.0000'))
        self.assertEqual(line.quality_delta, Decimal('2000.0000'))
        self.assertEqual(line.amount, Decimal('-38000.0000'))

        services.confirm_price_adjustment(adjustment, operator=self.admin)
        adjustment = services.invoice_price_adjustment(
            adjustment, doc_date=date(2026, 11, 23), operator=self.admin,
        )
        invoice = adjustment.invoice
        self.assertTrue(invoice.is_return)
        self.assertEqual(invoice.return_of_id, settlement.invoice_id)
        self.assertEqual(invoice.return_ar_adjusted, Decimal('38000.0000'))
        self.assertIsNone(invoice.refund_payable_id)
        original_ar.refresh_from_db()
        self.assertEqual(original_ar.amount, Decimal('342000.00'))

    def test_only_invoiced_pending_settlement_can_adjust(self):
        contract = self.pending_contract()
        order = self.signed_order(contract=contract)
        self.confirmed_inspection(order, '15')
        draft = services.create_settlement(
            contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已开票'):
            services.create_price_adjustment(draft, operator=self.admin)

        order2 = self.signed_order(planned_qty=Decimal('100'))
        self.confirmed_inspection(order2, '15')
        settlement = services.create_settlement(
            self.contract, [order2], period='2026-11',
            doc_date=date(2026, 11, 20), operator=self.admin,
        )
        services.confirm_settlement(settlement)
        settlement = services.invoice_settlement(settlement)
        with self.assertRaisesMessage(ValueError, '没有暂定价明细'):
            services.create_price_adjustment(settlement, operator=self.admin)

    def test_draft_update_void_and_recreate(self):
        self.quote(date(2026, 11, 10), '550')
        settlement = self.invoiced_settlement()
        adjustment = services.create_price_adjustment(settlement, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '只有已确认'):
            services.invoice_price_adjustment(adjustment)
        with self.assertRaisesMessage(ValueError, '只有已开票'):
            services.close_price_adjustment(adjustment)

        adjustment = services.void_price_adjustment(adjustment, operator=self.admin)
        self.assertEqual(adjustment.status, PriceAdjustment.Status.VOIDED)
        self.assertEqual(adjustment.doc_status, DocStatus.VOIDED)
        with self.assertRaisesMessage(ValueError, '不能作废'):
            services.void_price_adjustment(adjustment)

        again = services.create_price_adjustment(settlement, operator=self.admin)
        self.assertNotEqual(again.pk, adjustment.pk)
        self.assertEqual(again.status, PriceAdjustment.Status.DRAFT)
        with self.assertRaisesMessage(ValueError, '草稿'):
            services.confirm_price_adjustment(adjustment)


class TradeT5ApiTest(TradeT3Base):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token=None):
        token = token or self.admin_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def quote(self, day, price):
        return services.upsert_quote(
            self.index, day, Decimal(price), status='confirmed',
        )

    def pending_settlement(self):
        contract = services.create_contract(
            partner=self.customer, contract_type='spot', sign_date=SIGN_DATE,
            currency=self.cny, uom=self.kg,
            pricing_mode=TradeContract.PricingMode.PENDING,
            price_index=self.index,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        order = self.signed_order(contract=contract)
        self.confirmed_inspection(order, '15')
        settlement = services.create_settlement(
            contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            operator=self.admin,
        )
        services.confirm_settlement(settlement)
        return services.invoice_settlement(settlement)

    def long_term_contract(self):
        contract = services.create_contract(
            partner=self.customer, contract_type='long_term',
            sign_date=SIGN_DATE, valid_from=date(2026, 1, 1),
            valid_to=date(2026, 6, 30), currency=self.cny, uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal('1200'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        return contract

    def test_t5_endpoints_require_permission(self):
        urls = (
            '/api/trade/adjustments/',
            '/api/trade/reports/execution/',
            f'/api/trade/contracts/{self.contract.pk}/execution/',
            f'/api/trade/contracts/{self.contract.pk}/sampling-window/',
        )
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 401, url)
        for url in urls:
            self.auth(self.plain_token)
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.auth(self.plain_token)
        self.assertEqual(self.client.post(
            f'/api/trade/contracts/{self.contract.pk}/generate-plans/', {},
            format='json',
        ).status_code, 403)
        self.assertEqual(self.client.post(
            '/api/trade/adjustments/', {}, format='json',
        ).status_code, 403)

    def test_meta_contains_t5_options(self):
        self.auth()
        response = self.client.get('/api/trade/meta/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [row['value'] for row in response.data['sampling_bases']],
            ['natural', 'workday', 'delivery'],
        )
        self.assertTrue(response.data['adjustment_statuses'])

    def test_adjustment_api_flow(self):
        self.quote(date(2026, 11, 10), '550')
        self.quote(date(2026, 11, 20), '600')
        settlement = self.pending_settlement()
        self.auth()
        created = self.client.post('/api/trade/adjustments/', {
            'settlement_id': settlement.pk, 'doc_date': '2026-11-22',
            'note': '指数补差',
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        adjustment_id = created.data['id']
        self.assertTrue(created.data['doc_no'].startswith('PA'))
        self.assertEqual(created.data['status'], 'draft')
        self.assertEqual(created.data['qty'], '800.0000')
        self.assertEqual(created.data['provisional_price'], '500.000000')
        self.assertEqual(created.data['final_price'], '575.000000')
        self.assertEqual(created.data['amount'], '57000.0000')
        self.assertEqual(created.data['window_start'], '2026-11-01')
        self.assertEqual(len(created.data['lines']), 1)
        self.assertEqual(created.data['lines'][0]['price_amount'], '60000.0000')

        listing = self.client.get(
            f'/api/trade/adjustments/?contract_id={settlement.contract_id}',
        )
        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual(listing.data['count'], 1)

        detail = self.client.get(f'/api/trade/adjustments/{adjustment_id}/')
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(detail.data['doc_no'], created.data['doc_no'])

        patched = self.client.patch(
            f'/api/trade/adjustments/{adjustment_id}/', {'note': '改备注'},
            format='json',
        )
        self.assertEqual(patched.status_code, 200, patched.data)
        self.assertEqual(patched.data['note'], '改备注')

        confirmed = self.client.post(
            f'/api/trade/adjustments/{adjustment_id}/confirm/',
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertEqual(confirmed.data['status'], 'confirmed')

        invoiced = self.client.post(
            f'/api/trade/adjustments/{adjustment_id}/invoice/',
        )
        self.assertEqual(invoiced.status_code, 200, invoiced.data)
        self.assertEqual(invoiced.data['status'], 'invoiced')
        self.assertTrue(invoiced.data['invoice_no'])

        closed = self.client.post(f'/api/trade/adjustments/{adjustment_id}/close/')
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data['status'], 'closed')

    def test_generate_plans_and_execution_api(self):
        contract = self.long_term_contract()
        self.auth()
        generated = self.client.post(
            f'/api/trade/contracts/{contract.pk}/generate-plans/',
            {'start_period': '2026-01', 'end_period': '2026-06'}, format='json',
        )
        self.assertEqual(generated.status_code, 201, generated.data)
        self.assertEqual(generated.data['count'], 6)
        self.assertEqual(len(generated.data['results']), 6)

        execution = self.client.get(
            f'/api/trade/contracts/{contract.pk}/execution/',
        )
        self.assertEqual(execution.status_code, 200, execution.data)
        self.assertEqual(execution.data['planned_qty'], Decimal('1200.0000'))
        self.assertEqual(execution.data['months_total'], 6)
        self.assertEqual(execution.data['months_elapsed'], 6)
        self.assertEqual(execution.data['expected_qty'], Decimal('1200.0000'))
        # 尚无实提，长协滞后预警应为 True
        self.assertTrue(execution.data['behind'])

        preview = self.client.get(
            f'/api/trade/contracts/{contract.pk}/sampling-window/?period=2026-11',
        )
        self.assertEqual(preview.status_code, 200, preview.data)
        self.assertEqual(preview.data['window_start'], date(2026, 11, 1))
        self.assertFalse(preview.data['rows'][0]['applicable'])

    def test_report_endpoints(self):
        order, _transport = self.signed_order(with_transport=True, rate=Decimal('10'))
        self.confirmed_inspection(order, '15')
        settlement = services.create_settlement(
            self.contract, [order], period='2026-11', doc_date=date(2026, 11, 20),
            operator=self.admin,
        )
        services.confirm_settlement(settlement)
        services.invoice_settlement(settlement)
        self.auth()

        execution = self.client.get('/api/trade/reports/execution/')
        self.assertEqual(execution.status_code, 200, execution.data)
        self.assertGreaterEqual(execution.data['count'], 1)
        self.assertIn('delivered_qty', execution.data['totals'])

        weigh = self.client.get('/api/trade/reports/weigh/')
        self.assertEqual(weigh.status_code, 200, weigh.data)
        self.assertEqual(weigh.data['count'], 1)
        row = weigh.data['results'][0]
        self.assertEqual(row['planned_qty'], Decimal('100.0000'))
        self.assertEqual(row['actual_qty'], Decimal('800.0000'))
        self.assertEqual(row['variance_qty'], Decimal('700.0000'))

        quality = self.client.get('/api/trade/reports/quality/')
        self.assertEqual(quality.status_code, 200, quality.data)
        self.assertEqual(quality.data['count'], 1)
        self.assertEqual(
            quality.data['totals']['adjust_amount'], Decimal('-20000.0000'),
        )
        self.assertEqual(quality.data['totals']['penalty_count'], 1)

        freight = self.client.get('/api/trade/reports/freight/')
        self.assertEqual(freight.status_code, 200, freight.data)
        self.assertEqual(freight.data['count'], 1)
        freight_row = freight.data['results'][0]
        self.assertEqual(freight_row['final_amount'], Decimal('381000.0000'))
        self.assertEqual(freight_row['freight_cost'], Decimal('1000.0000'))
        self.assertEqual(freight_row['net_amount'], Decimal('380000.0000'))

        inventory = self.client.get('/api/trade/reports/inventory/')
        self.assertEqual(inventory.status_code, 200, inventory.data)
        self.assertIn('stock', inventory.data)
        self.assertIn('in_transit', inventory.data)

        self.assertEqual(
            self.client.get('/api/trade/reports/unknown/').status_code, 404,
        )