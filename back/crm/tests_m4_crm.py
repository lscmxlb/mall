"""M4-6 CRM：线索资格/转商机、阶段推进、报价转化、合同与活动。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from partners.models import BusinessPartner
from products.models import Product, Sku
from sales.models import Quotation

from . import services
from .models import (
    CRMActivity,
    CRMContract,
    Lead,
    Opportunity,
    SalesStage,
)

User = get_user_model()


class CRMBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('crm_admin', 'crm@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('crm_user', 'crm2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.product = Product.objects.create(
            title='CRM 测试商品', status='published', content='test', has_specs=False)
        cls.sku = Sku.objects.create(
            product=cls.product, code='CRM-SKU-1', price=Decimal('100.00'))
        cls.partner = BusinessPartner.objects.create(
            type=BusinessPartner.Type.CUSTOMER, name='CRM 客户')

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_lead(self, **kwargs):
        defaults = dict(
            name='测试线索公司', contact_person='张三', phone='13800000000',
            estimated_value=Decimal('10000'), owner=self.admin, operator=self.admin,
        )
        defaults.update(kwargs)
        return services.create_lead(**defaults)

    def make_opportunity(self, **kwargs):
        defaults = dict(
            name='测试商机', partner=self.partner, amount=Decimal('10000'),
            owner=self.admin, operator=self.admin,
        )
        defaults.update(kwargs)
        return services.create_opportunity(**defaults)


class CRMStageLeadTests(CRMBase):
    def test_seed_stages_and_sources(self):
        self.assertTrue(SalesStage.objects.filter(is_won=True).exists())
        self.assertTrue(SalesStage.objects.filter(is_lost=True).exists())
        self.assertGreaterEqual(SalesStage.objects.count(), 6)

    def test_lead_requires_qualification_before_convert(self):
        lead = self.make_lead()
        self.assertTrue(lead.code.startswith('LEAD'))
        self.assertEqual(lead.status, Lead.Status.NEW)
        with self.assertRaisesMessage(ValueError, '尚未通过资格确认'):
            services.convert_lead(lead, operator=self.admin)

        qualification = services.qualify_lead(
            lead, score=80, budget=True, authority=True, need=True, timing=True,
            qualified=True, operator=self.admin)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.QUALIFIED)
        self.assertTrue(qualification.qualified)

        opportunity = services.convert_lead(lead, operator=self.admin)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.CONVERTED)
        self.assertIsNotNone(lead.partner_id)
        self.assertEqual(opportunity.lead_id, lead.pk)
        self.assertEqual(opportunity.partner_id, lead.partner_id)
        self.assertTrue(opportunity.code.startswith('OPP'))
        self.assertEqual(opportunity.stage.code, 'lead')

    def test_lead_rating_and_delete_guards(self):
        lead = self.make_lead(rating=Lead.Rating.HOT)
        self.assertEqual(lead.rating, Lead.Rating.HOT)
        with self.assertRaisesMessage(ValueError, '线索评级不合法'):
            self.make_lead(rating='unknown')
        services.qualify_lead(lead, score=60, qualified=True, operator=self.admin)
        services.convert_lead(lead, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已转商机的线索不能删除'):
            services.delete_lead(lead)


class CRMOpportunityTests(CRMBase):
    def test_stage_advance_and_win_lose(self):
        opportunity = self.make_opportunity()
        negotiation = SalesStage.objects.get(code='negotiation')
        opportunity = services.advance_opportunity(
            opportunity, negotiation, operator=self.admin)
        self.assertEqual(opportunity.probability, 75)
        self.assertEqual(opportunity.status, Opportunity.Status.OPEN)

        won = services.win_opportunity(opportunity, operator=self.admin)
        self.assertEqual(won.status, Opportunity.Status.WON)
        self.assertEqual(won.stage.code, 'won')
        self.assertIsNotNone(won.closed_at)
        with self.assertRaisesMessage(ValueError, '已关闭的商机不能推进阶段'):
            services.advance_opportunity(won, negotiation)

        other = self.make_opportunity(name='输单商机')
        lost = services.lose_opportunity(other, operator=self.admin)
        self.assertEqual(lost.status, Opportunity.Status.LOST)

    def test_quotation_conversion(self):
        opportunity = self.make_opportunity()
        quotation = services.create_quotation_from_opportunity(
            opportunity,
            lines=[{'sku_id': self.sku.pk, 'quantity': '2', 'unit_price': '100'}],
            operator=self.admin,
        )
        opportunity.refresh_from_db()
        self.assertIsInstance(quotation, Quotation)
        self.assertEqual(quotation.partner_id, self.partner.pk)
        self.assertEqual(quotation.total_amount, Decimal('200.00'))
        self.assertEqual(opportunity.quotation_id, quotation.pk)

        with self.assertRaisesMessage(ValueError, '明细必须指定 SKU'):
            services.create_quotation_from_opportunity(
                opportunity, lines=[{'quantity': '1'}], operator=self.admin)

    def test_contract_and_funnel(self):
        opportunity = self.make_opportunity(amount=Decimal('5000'))
        contract = services.create_contract(
            name='年度框架合同', partner=self.partner, amount=Decimal('5000'),
            opportunity=opportunity, operator=self.admin,
        )
        self.assertTrue(contract.code.startswith('CTR'))
        self.assertEqual(contract.status, CRMContract.Status.DRAFT)
        with self.assertRaisesMessage(ValueError, '商机已关联合同'):
            services.delete_opportunity(opportunity)

        stats = {row['code']: row for row in services.funnel_stats()}
        self.assertEqual(stats['lead']['count'], 1)
        self.assertEqual(stats['lead']['amount'], '5000.00')


class CRMActivityTests(CRMBase):
    def test_activity_lifecycle(self):
        lead = self.make_lead()
        activity = services.create_activity(
            subject='电话回访', activity_type=CRMActivity.Type.CALL,
            lead=lead, operator=self.admin,
        )
        self.assertEqual(activity.status, CRMActivity.Status.PLANNED)
        activity = services.complete_activity(
            activity, outcome='客户有采购计划', operator=self.admin)
        self.assertEqual(activity.status, CRMActivity.Status.DONE)
        self.assertIsNotNone(activity.completed_at)
        with self.assertRaisesMessage(ValueError, '仅计划中的活动可以完成'):
            services.complete_activity(activity)

        with self.assertRaisesMessage(ValueError, '必须关联线索'):
            services.create_activity(subject='孤立活动', operator=self.admin)

        planned = services.create_activity(
            subject='待拜访', opportunity=None, lead=lead, operator=self.admin)
        cancelled = services.cancel_activity(planned)
        self.assertEqual(cancelled.status, CRMActivity.Status.CANCELLED)


class CRMAPITests(CRMBase):
    def test_anonymous_and_plain_forbidden(self):
        client = APIClient()
        self.assertEqual(client.get('/api/crm/leads/').status_code, 401)
        self.assertEqual(
            self.api(self.plain_token).get('/api/crm/leads/').status_code, 403)

    def test_lead_api_full_flow(self):
        client = self.api()
        response = client.post('/api/crm/leads/create/', {
            'name': 'API 线索', 'contact_person': '李四', 'phone': '13900000000',
            'estimated_value': '8000',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        lead_id = response.data['id']
        self.assertTrue(response.data['code'].startswith('LEAD'))
        self.assertEqual(response.data['status'], 'new')

        response = client.post(f'/api/crm/leads/{lead_id}/qualify/', {
            'score': 70, 'budget': True, 'authority': True, 'need': True,
            'timing': True, 'qualified': True,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['qualified'])

        response = client.post(f'/api/crm/leads/{lead_id}/convert/', {}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        opportunity_id = response.data['id']
        self.assertEqual(response.data['lead_code'], response.data.get('lead_code'))

        response = client.get('/api/crm/opportunities/')
        self.assertEqual(response.data['count'], 1)

        response = client.post(f'/api/crm/opportunities/{opportunity_id}/quote/', {
            'lines': [{'sku_id': self.sku.pk, 'quantity': '1', 'unit_price': '120'}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['quotation']['total_amount'], '120.00')

        response = client.post(f'/api/crm/opportunities/{opportunity_id}/contract/', {
            'name': 'API 合同', 'amount': '120',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data['code'].startswith('CTR'))

        response = client.get('/api/crm/funnel/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['stages'])

    def test_activity_api_and_validation(self):
        client = self.api()
        lead = self.make_lead()
        response = client.post('/api/crm/activities/', {
            'subject': '上门拜访', 'activity_type': 'meeting', 'lead_id': lead.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        activity_id = response.data['id']
        response = client.post(f'/api/crm/activities/{activity_id}/complete/', {
            'outcome': '确认预算',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'done')

        response = client.post('/api/crm/leads/create/', {'name': ''}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_stage_api_guard(self):
        client = self.api()
        response = client.post('/api/crm/stages/', {
            'code': 'demo_stage', 'name': '演示阶段', 'probability': 30,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        stage_id = response.data['id']
        response = client.put(f'/api/crm/stages/{stage_id}/', {
            'code': 'demo_stage', 'name': '演示阶段2', 'probability': 40,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['name'], '演示阶段2')
