"""M6-1 大宗交易 T1：合同状态机、定价解析、付款节点/定金/授信与 API 权限。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from common_doc.doc_status import DocStatus
from common_doc.models import Currency, UOM
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalPolicy
from workflow.services import approve_record, pending_approval_for, reject_record

from . import services
from .models import (
    CreditLimit,
    CustomerPriceAgreement,
    Deposit,
    PriceIndex,
    TradeContract,
    TradeContractLine,
    TradePaymentNode,
)

User = get_user_model()

SIGN_DATE = date(2026, 11, 1)
QUOTE_DAY = date(2026, 11, 10)


class TradeBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cny = Currency.objects.get(code='CNY')
        cls.kg = UOM.objects.get(symbol='kg')
        cls.g = UOM.objects.get(symbol='g')
        cls.admin = User.objects.create_superuser('trade_admin', 'trade@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('trade_plain', 'tradeplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.customer = BusinessPartner.objects.create(
            name='大宗客户', type=BusinessPartner.Type.CUSTOMER, credit_days=30,
        )
        cls.product = Product.objects.create(
            title='动力煤', slug='bulk-coal', content='', status='published', uom=cls.kg,
        )
        cls.sku = ensure_default_sku(cls.product, price='500.00')
        cls.index = PriceIndex.objects.create(
            code='CCI5500', name='动力煤 5500 指数', currency=cls.cny, uom=cls.kg,
            quote_unit='元/吨',
        )

    def make_contract(self, **kwargs):
        defaults = dict(
            partner=self.customer,
            contract_type=TradeContract.ContractType.SPOT,
            sign_date=SIGN_DATE,
            currency=self.cny,
            uom=self.kg,
            lines=[{'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
            operator=self.admin,
        )
        defaults.update(kwargs)
        return services.create_contract(**defaults)

    def make_flow(self, name='大宗合同审批流'):
        flow = ApprovalFlow.objects.create(name=name, created_by=self.admin)
        ApprovalNode.objects.create(
            flow=flow, name='大宗主管', order=1, node_type='user', user_id=self.admin.pk,
        )
        return flow

    def make_policy(self, flow, condition=None):
        return ApprovalPolicy.objects.create(
            name='大宗合同策略', doc_type='trade_contract', flow=flow,
            condition=condition, priority=1,
        )


class ContractPricingTest(TradeBase):
    def test_create_fixed_contract_converts_uom_and_amount(self):
        contract = self.make_contract(lines=[{
            'sku': self.sku, 'qty': Decimal('2000'), 'uom': self.g,
            'fixed_price': Decimal('2.5'),
        }])
        self.assertTrue(contract.doc_no.startswith('TC'))
        line = contract.lines.get()
        self.assertEqual(line.qty_base, Decimal('2.0000'))
        self.assertEqual(line.amount, Decimal('5000.0000'))
        self.assertEqual(contract.total_amount, Decimal('5000.0000'))
        self.assertEqual(contract.total_qty, Decimal('2000.0000'))
        self.assertEqual(contract.status, TradeContract.Status.DRAFT)
        self.assertEqual(contract.doc_status, DocStatus.DRAFTED)

    def test_fixed_price_falls_back_to_agreement(self):
        CustomerPriceAgreement.objects.create(
            partner=self.customer, sku=self.sku, uom=self.kg, price=Decimal('480'),
            currency=self.cny, valid_from=SIGN_DATE - timedelta(days=10),
        )
        contract = self.make_contract(
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg,
                    'fixed_price': Decimal('0')}],
        )
        self.assertEqual(contract.lines.get().amount, Decimal('4800.0000'))
        services.validate_contract_for_activation(contract)

    def test_floating_price_uses_confirmed_quotes_average_plus_premium(self):
        services.upsert_quote(self.index, QUOTE_DAY, Decimal('100'), status='confirmed')
        services.upsert_quote(
            self.index, QUOTE_DAY + timedelta(days=1), Decimal('200'), status='draft',
        )
        services.upsert_quote(
            self.index, QUOTE_DAY + timedelta(days=2), Decimal('120'), status='confirmed',
        )
        contract = self.make_contract(
            pricing_mode=TradeContract.PricingMode.FLOATING,
            price_index=self.index, premium=Decimal('5'),
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg}],
        )
        line = contract.lines.get()
        info = services.resolve_line_price(
            contract, line, window_start=QUOTE_DAY, window_end=QUOTE_DAY + timedelta(days=2),
        )
        self.assertEqual(info['unit_price'], Decimal('115.000000'))
        self.assertEqual(info['quote_count'], 2)
        self.assertEqual(info['premium'], Decimal('5.000000'))
        self.assertTrue(info['is_final'])

    def test_floating_requires_index(self):
        with self.assertRaisesMessage(ValueError, '基准价指数'):
            self.make_contract(pricing_mode=TradeContract.PricingMode.FLOATING)

    def test_sample_average_without_confirmed_quotes_raises(self):
        services.upsert_quote(self.index, QUOTE_DAY, Decimal('100'), status='voided')
        with self.assertRaisesMessage(ValueError, '无已确认行情'):
            services.sample_average(self.index, QUOTE_DAY, QUOTE_DAY)

    def test_pending_price_requires_provisional(self):
        contract = self.make_contract(
            pricing_mode=TradeContract.PricingMode.PENDING,
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg}],
        )
        with self.assertRaisesMessage(ValueError, '暂定价'):
            services.resolve_line_price(contract, contract.lines.get())
        info = services.resolve_line_price(
            contract, contract.lines.get(), provisional_price=Decimal('450'),
        )
        self.assertFalse(info['is_final'])
        self.assertEqual(info['unit_price'], Decimal('450.000000'))

    def test_locked_price_requires_lock_and_resolves(self):
        contract = self.make_contract(
            pricing_mode=TradeContract.PricingMode.LOCKED,
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg}],
        )
        with self.assertRaisesMessage(ValueError, '锁价'):
            services.submit_contract(contract, operator=self.admin)
        services.lock_price(
            contract, Decimal('520'), SIGN_DATE, reason='点价',
            operator=self.admin,
        )
        info = services.resolve_line_price(
            contract, contract.lines.get(), as_of=SIGN_DATE,
        )
        self.assertEqual(info['unit_price'], Decimal('520.000000'))
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.ACTIVE)

    def test_line_level_pricing_override(self):
        contract = self.make_contract(
            pricing_mode=TradeContract.PricingMode.FIXED,
            lines=[
                {'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg,
                 'fixed_price': Decimal('500')},
                {'sku': self.sku, 'qty': Decimal('5'), 'uom': self.kg,
                 'pricing_mode': TradeContract.PricingMode.PENDING, 'fixed_price': Decimal('0')},
            ],
        )
        fixed_line, pending_line = contract.lines.order_by('line_no')
        self.assertEqual(services.effective_mode(fixed_line, contract), 'fixed')
        self.assertEqual(services.effective_mode(pending_line, contract), 'pending')
        with self.assertRaisesMessage(ValueError, '暂定价'):
            services.contract_price_snapshot(contract)

    def test_quote_upsert_is_unique_per_day(self):
        services.upsert_quote(self.index, QUOTE_DAY, Decimal('100'))
        services.upsert_quote(self.index, QUOTE_DAY, Decimal('105'))
        self.assertEqual(self.index.quotes.count(), 1)
        self.assertEqual(self.index.quotes.get().price, Decimal('105.000000'))


class ContractLifecycleTest(TradeBase):
    def test_submit_without_policy_activates_and_lifecycle(self):
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.ACTIVE)
        self.assertEqual(contract.doc_status, DocStatus.IN_PROGRESS)
        self.assertIsNotNone(contract.activated_at)

        services.apply_contract_action(contract, 'execute', operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.EXECUTING)

        services.apply_contract_action(contract, 'complete', operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.COMPLETED)
        self.assertEqual(contract.doc_status, DocStatus.COMPLETED)
        self.assertIsNotNone(contract.completed_at)

        services.apply_contract_action(contract, 'close', operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.CLOSED)
        self.assertEqual(contract.doc_status, DocStatus.CLOSED)

    def test_submit_with_policy_waits_for_approval(self):
        flow = self.make_flow()
        self.make_policy(flow)
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.PENDING_APPROVAL)
        record = pending_approval_for(contract)
        self.assertIsNotNone(record)
        self.assertEqual(record.doc_type, 'trade_contract')

        approve_record(record, self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.ACTIVE)

    def test_reject_returns_to_draft(self):
        flow = self.make_flow()
        self.make_policy(flow, condition={'amount_gte': 1})
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.PENDING_APPROVAL)
        reject_record(pending_approval_for(contract), self.admin, '价格待复核')
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.DRAFT)
        self.assertEqual(contract.doc_status, DocStatus.DRAFTED)
        services.submit_contract(contract, operator=self.admin)
        self.assertIsNotNone(pending_approval_for(contract))

    def test_complete_requires_active_status(self):
        contract = self.make_contract()
        with self.assertRaisesMessage(ValueError, '已生效或执行中'):
            services.apply_contract_action(contract, 'complete', operator=self.admin)

    def test_terminate_active_contract(self):
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        services.apply_contract_action(contract, 'terminate', operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.TERMINATED)
        self.assertEqual(contract.doc_status, DocStatus.VOIDED)

    def test_update_and_delete_only_draft(self):
        contract = self.make_contract()
        services.update_contract(contract, note='改备注')
        contract.refresh_from_db()
        self.assertEqual(contract.note, '改备注')

        services.submit_contract(contract, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '草稿'):
            services.update_contract(contract, note='再改')
        with self.assertRaisesMessage(ValueError, '草稿'):
            services.delete_contract(contract)

    def test_activation_validates_lines_total_qty(self):
        contract = self.make_contract(
            lines=[{'sku': self.sku, 'qty': Decimal('10'), 'uom': self.kg,
                    'fixed_price': Decimal('500')}],
        )
        TradeContractLine.objects.filter(contract=contract).delete()
        with self.assertRaisesMessage(ValueError, '至少需要一行明细'):
            services.submit_contract(contract, operator=self.admin)


class CreditLimitTest(TradeBase):
    def test_credit_limit_blocks_activation(self):
        services.set_credit_limit(
            self.customer, self.cny, Decimal('1000'), operator=self.admin,
        )
        contract = self.make_contract()  # 100 × 500 = 50000
        with self.assertRaisesMessage(ValueError, '授信额度不足'):
            services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.DRAFT)

    def test_credit_usage_syncs_on_activate_and_complete(self):
        services.set_credit_limit(
            self.customer, self.cny, Decimal('100000'), operator=self.admin,
        )
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        limit = CreditLimit.objects.get(partner=self.customer, currency=self.cny)
        self.assertEqual(limit.used_amount, Decimal('50000.0000'))
        self.assertEqual(limit.available_amount, Decimal('50000.0000'))

        services.apply_contract_action(contract, 'complete', operator=self.admin)
        limit.refresh_from_db()
        self.assertEqual(limit.used_amount, Decimal('0.0000'))

    def test_suspended_limit_is_ignored(self):
        services.set_credit_limit(
            self.customer, self.cny, Decimal('1'),
            status=CreditLimit.Status.SUSPENDED, operator=self.admin,
        )
        contract = self.make_contract()
        services.submit_contract(contract, operator=self.admin)
        contract.refresh_from_db()
        self.assertEqual(contract.status, TradeContract.Status.ACTIVE)


class PaymentAndDepositTest(TradeBase):
    def test_set_payment_nodes_derives_amounts_and_limits_ratio(self):
        contract = self.make_contract()
        nodes = services.set_payment_nodes(contract, [
            {'trigger': 'sign', 'ratio': Decimal('30'), 'due_days': 0},
            {'trigger': 'arrival', 'ratio': Decimal('70'), 'due_days': 30},
        ])
        self.assertEqual(len(nodes), 2)
        self.assertEqual(nodes[0].amount, Decimal('15000.0000'))
        self.assertEqual(nodes[1].amount, Decimal('35000.0000'))
        self.assertEqual(nodes[1].due_date, SIGN_DATE + timedelta(days=30))

        with self.assertRaisesMessage(ValueError, '不能超过 100%'):
            services.set_payment_nodes(contract, [
                {'trigger': 'sign', 'ratio': Decimal('60')},
                {'trigger': 'arrival', 'ratio': Decimal('50')},
            ])

    def test_payment_node_pay_and_locked_rearrange(self):
        contract = self.make_contract()
        nodes = services.set_payment_nodes(
            contract, [{'trigger': 'sign', 'ratio': Decimal('100')}],
        )
        node = nodes[0]
        services.payment_node_action(node, 'pay')
        node.refresh_from_db()
        self.assertEqual(node.status, TradePaymentNode.Status.PAID)
        self.assertIsNotNone(node.paid_at)
        with self.assertRaisesMessage(ValueError, '已收款'):
            services.set_payment_nodes(
                contract, [{'trigger': 'sign', 'ratio': Decimal('100')}],
            )

    def test_create_payment_node_rejects_invalid_trigger(self):
        contract = self.make_contract()
        with self.assertRaisesMessage(ValueError, '触发节点非法'):
            services.create_payment_node(contract, trigger='unknown', ratio=10)

    def test_deposit_flow(self):
        contract = self.make_contract(deposit_required=True, deposit_amount=Decimal('5000'))
        deposit = services.create_deposit(contract, amount=Decimal('5000'))
        self.assertEqual(deposit.status, Deposit.Status.PENDING)
        with self.assertRaisesMessage(ValueError, '已收付'):
            services.deposit_action(deposit, 'apply')
        services.deposit_action(deposit, 'receive')
        services.deposit_action(deposit, 'apply')
        deposit.refresh_from_db()
        self.assertEqual(deposit.status, Deposit.Status.APPLIED)
        self.assertIsNotNone(deposit.applied_at)

    def test_deposit_refund_path(self):
        contract = self.make_contract()
        deposit = services.create_deposit(contract, amount=Decimal('1000'))
        services.deposit_action(deposit, 'receive')
        services.deposit_action(deposit, 'refund')
        deposit.refresh_from_db()
        self.assertEqual(deposit.status, Deposit.Status.REFUNDED)

    def test_deposit_required_blocks_activation_without_amount(self):
        contract = self.make_contract(deposit_required=True, deposit_amount=Decimal('0'))
        with self.assertRaisesMessage(ValueError, '定金'):
            services.submit_contract(contract, operator=self.admin)


class TradeApiTest(TradeBase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def payload(self, **overrides):
        data = {
            'partner_id': self.customer.pk,
            'contract_type': 'spot',
            'sign_date': SIGN_DATE.isoformat(),
            'currency_id': self.cny.pk,
            'uom_id': self.kg.pk,
            'pricing_mode': 'fixed',
            'lines': [{
                'sku_id': self.sku.pk, 'uom_id': self.kg.pk,
                'qty': '100', 'fixed_price': '500',
            }],
        }
        data.update(overrides)
        return data

    def test_unauthenticated_is_401(self):
        response = self.client.get('/api/trade/contracts/')
        self.assertEqual(response.status_code, 401)

    def test_user_without_permission_is_403(self):
        self.auth(self.plain_token)
        response = self.client.get('/api/trade/contracts/')
        self.assertEqual(response.status_code, 403)

    def test_contract_crud_and_actions(self):
        self.auth(self.admin_token)
        created = self.client.post('/api/trade/contracts/', self.payload(), format='json')
        self.assertEqual(created.status_code, 201, created.data)
        contract_id = created.data['id']
        self.assertTrue(created.data['doc_no'].startswith('TC'))
        self.assertEqual(created.data['lines'][0]['amount'], '50000.0000')

        listing = self.client.get('/api/trade/contracts/?status=draft')
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data['count'], 1)

        detail = self.client.get(f'/api/trade/contracts/{contract_id}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.data['lines']), 1)

        patched = self.client.patch(
            f'/api/trade/contracts/{contract_id}/', {'note': '首船 11 月'}, format='json',
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data['note'], '首船 11 月')

        submitted = self.client.post(f'/api/trade/contracts/{contract_id}/submit/')
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.assertEqual(submitted.data['status'], 'active')

        executed = self.client.post(f'/api/trade/contracts/{contract_id}/execute/')
        self.assertEqual(executed.status_code, 200)
        self.assertEqual(executed.data['status'], 'executing')

        snapshot = self.client.get(f'/api/trade/contracts/{contract_id}/prices/')
        self.assertEqual(snapshot.status_code, 200)
        self.assertEqual(snapshot.data['total_amount'], '50000.0000')

    def test_payment_nodes_and_deposits_api(self):
        self.auth(self.admin_token)
        created = self.client.post('/api/trade/contracts/', self.payload(), format='json')
        contract_id = created.data['id']
        nodes = self.client.post(
            f'/api/trade/contracts/{contract_id}/payment-nodes/',
            {'rows': [
                {'trigger': 'sign', 'ratio': '30', 'due_days': 0},
                {'trigger': 'arrival', 'ratio': '70', 'due_days': 15},
            ]},
            format='json',
        )
        self.assertEqual(nodes.status_code, 201, nodes.data)
        self.assertEqual(len(nodes.data), 2)

        deposit = self.client.post(
            f'/api/trade/contracts/{contract_id}/deposits/',
            {'amount': '5000', 'direction': 'receive'}, format='json',
        )
        self.assertEqual(deposit.status_code, 201, deposit.data)
        deposit_id = deposit.data['id']
        received = self.client.post(f'/api/trade/deposits/{deposit_id}/receive/')
        self.assertEqual(received.status_code, 200)
        self.assertEqual(received.data['status'], 'received')

    def test_index_quote_and_credit_api(self):
        self.auth(self.admin_token)
        quote = self.client.post(
            f'/api/trade/indexes/{self.index.pk}/quotes/',
            {'quote_date': QUOTE_DAY.isoformat(), 'price': '505.5'}, format='json',
        )
        self.assertEqual(quote.status_code, 201, quote.data)
        sample = self.client.get(
            f'/api/trade/indexes/{self.index.pk}/sample/'
            f'?start={QUOTE_DAY.isoformat()}&end={QUOTE_DAY.isoformat()}',
        )
        self.assertEqual(sample.status_code, 200)
        self.assertEqual(sample.data['quote_count'], 1)

        credit = self.client.post(
            '/api/trade/credit-limits/set/',
            {'partner_id': self.customer.pk, 'currency_id': self.cny.pk,
             'limit_amount': '200000'},
            format='json',
        )
        self.assertEqual(credit.status_code, 201, credit.data)
        self.assertEqual(credit.data['available_amount'], '200000.0000')

    def test_meta_requires_contract_permission(self):
        self.auth(self.plain_token)
        self.assertEqual(self.client.get('/api/trade/meta/').status_code, 403)
        self.auth(self.admin_token)
        response = self.client.get('/api/trade/meta/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['partners']), 1)