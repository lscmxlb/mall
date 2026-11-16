"""M3-8 营销战役与渠道：校验、编号、数据范围与 API。"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APIClient

from . import marketing_services as services
from .models import Campaign, Channel
from .tests import SalesBase


class MarketingBase(SalesBase):
    def make_channel(self, **kwargs):
        defaults = {
            'name': '线上商城', 'channel_type': Channel.Type.ONLINE,
            'operator': self.admin,
        }
        defaults.update(kwargs)
        return services.create_channel(**defaults)


class ChannelTest(MarketingBase):
    def test_create_channel_and_code(self):
        channel = self.make_channel()
        self.assertTrue(channel.code.startswith('CH'))
        self.assertEqual(channel.channel_type, Channel.Type.ONLINE)
        self.assertTrue(channel.is_active)

    def test_channel_validation(self):
        with self.assertRaisesMessage(ValueError, '名称不能为空'):
            self.make_channel(name=' ')
        with self.assertRaisesMessage(ValueError, '类型不正确'):
            self.make_channel(name='非法', channel_type='bad')
        self.make_channel(name='抖音', channel_type=Channel.Type.DOUYIN)
        with self.assertRaisesMessage(ValueError, '名称已存在'):
            self.make_channel(name='抖音')

    def test_channel_delete_guard(self):
        channel = self.make_channel()
        services.create_campaign(name='渠道战役', channel=channel, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已被战役引用'):
            services.delete_channel(channel)


class CampaignTest(MarketingBase):
    def test_create_campaign(self):
        channel = self.make_channel()
        campaign = services.create_campaign(
            name='双十一', channel=channel, start_date=date(2035, 11, 1),
            end_date=date(2035, 11, 11), budget=Decimal('10000'),
            actual_cost=Decimal('8000'), description='大促', operator=self.admin,
        )
        self.assertTrue(campaign.code.startswith('CP'))
        self.assertEqual(campaign.status, Campaign.Status.PLANNED)
        self.assertEqual(campaign.budget, Decimal('10000.00'))
        self.assertEqual(campaign.channel_id, channel.id)

    def test_campaign_validation(self):
        with self.assertRaisesMessage(ValueError, '名称不能为空'):
            services.create_campaign(name='')
        with self.assertRaisesMessage(ValueError, '开始日期'):
            services.create_campaign(
                name='日期', start_date=date(2035, 2, 1), end_date=date(2035, 1, 1),
            )
        with self.assertRaisesMessage(ValueError, '预算不能为负'):
            services.create_campaign(name='预算', budget=-1)
        with self.assertRaisesMessage(ValueError, '实际费用不能为负'):
            services.create_campaign(name='费用', actual_cost=-1)
        with self.assertRaisesMessage(ValueError, '状态不正确'):
            services.create_campaign(name='状态', status='bad')

    def test_update_campaign(self):
        campaign = services.create_campaign(name='战役', operator=self.admin)
        campaign = services.update_campaign(
            campaign, status=Campaign.Status.ACTIVE, actual_cost=Decimal('500'),
        )
        self.assertEqual(campaign.status, Campaign.Status.ACTIVE)
        self.assertEqual(campaign.actual_cost, Decimal('500.00'))
        with self.assertRaisesMessage(ValueError, '开始日期'):
            services.update_campaign(
                campaign, start_date=date(2035, 2, 1), end_date=date(2035, 1, 1),
            )


class MarketingApiTest(MarketingBase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, user='admin'):
        token = self.admin_token if user == 'admin' else self.plain_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_requires_auth_and_permission(self):
        response = self.client.get('/api/sales/campaigns/')
        self.assertEqual(response.status_code, 401)
        self.auth('plain')
        response = self.client.get('/api/sales/campaigns/')
        self.assertEqual(response.status_code, 403)

    def test_channel_api_crud(self):
        self.auth()
        response = self.client.post('/api/sales/channels/create/', {
            'name': 'API 渠道', 'channel_type': 'douyin',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        channel_id = response.json()['id']
        self.assertTrue(response.json()['code'].startswith('CH'))

        response = self.client.put(
            f'/api/sales/channels/{channel_id}/update/',
            {'name': 'API 渠道2', 'is_active': False}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['name'], 'API 渠道2')

        response = self.client.get('/api/sales/channels/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        response = self.client.delete(f'/api/sales/channels/{channel_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_campaign_api_flow(self):
        self.auth()
        response = self.client.post('/api/sales/channels/create/', {
            'name': '战役渠道', 'channel_type': 'wechat',
        }, format='json')
        channel_id = response.json()['id']

        response = self.client.post('/api/sales/campaigns/create/', {
            'name': 'API 战役', 'channel_id': channel_id,
            'start_date': '2035-01-01', 'end_date': '2035-01-31',
            'budget': '5000.00', 'actual_cost': '1200.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        campaign_id = payload['id']
        self.assertTrue(payload['code'].startswith('CP'))
        self.assertEqual(payload['channel_name'], '战役渠道')

        response = self.client.put(
            f'/api/sales/campaigns/{campaign_id}/update/',
            {'status': 'active'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'active')

        response = self.client.get('/api/sales/campaigns/?status=active')
        self.assertEqual(response.json()['count'], 1)

        response = self.client.delete(f'/api/sales/campaigns/{campaign_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_campaign_validation_api(self):
        self.auth()
        response = self.client.post('/api/sales/campaigns/create/', {
            'name': '坏日期', 'start_date': '2035-02-01', 'end_date': '2035-01-01',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('开始日期', response.json()['error'])

    def test_channel_delete_guard_api(self):
        self.auth()
        channel = self.make_channel(name='被引用渠道')
        services.create_campaign(name='引用战役', channel=channel, operator=self.admin)
        response = self.client.delete(f'/api/sales/channels/{channel.id}/delete/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('已被战役引用', response.json()['error'])