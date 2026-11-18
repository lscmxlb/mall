"""M4-8 工单与 SLA：类型/工单/处理记录/升级/邮件与售后互转。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from orders.models import Channel, Order, OrderAftersale

from . import services
from .models import Request, RequestEscalation, RequestType

User = get_user_model()


class RequestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('req_admin', 'r@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('req_user', 'r2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.type = RequestType.objects.filter(code='IT').first()
        if cls.type is None:
            cls.type = services.create_request_type(
                code='IT', name='IT 支持', response_hours=4, resolve_hours=48)

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_ticket(self, **kwargs):
        return services.create_request(
            request_type=self.type, summary='无法登录', operator=self.admin, **kwargs)

    def make_order(self, order_number='REQ-ORD-001', user=None, amount='500.00'):
        channel, _ = Channel.objects.get_or_create(
            code='mall', defaults={'name': '商城'})
        return Order.objects.create(
            user=user or self.plain, channel=channel, order_number=order_number,
            status='confirmed', total_amount=Decimal(amount),
            final_amount=Decimal(amount), payment_method='alipay',
        )


class RequestServiceTests(RequestBase):
    def test_create_due_dates_by_priority(self):
        ticket = self.make_ticket(priority=Request.Priority.URGENT, assigned_to=self.admin)
        self.assertEqual(ticket.status, Request.Status.IN_PROGRESS)
        self.assertLess(ticket.due_response_at, ticket.due_resolve_at)
        delta = ticket.due_response_at - timezone.now()
        self.assertLessEqual(delta, timedelta(hours=2, minutes=1))
        self.assertTrue(ticket.code.startswith('REQ'))

    def test_update_sets_first_response_and_resolve(self):
        ticket = self.make_ticket()
        self.assertIsNone(ticket.first_response_at)
        services.add_update(ticket, '已联系用户', operator=self.admin)
        ticket.refresh_from_db()
        self.assertIsNotNone(ticket.first_response_at)
        self.assertEqual(ticket.status, Request.Status.IN_PROGRESS)
        services.resolve_request(ticket, body='已恢复', operator=self.admin)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Request.Status.RESOLVED)
        self.assertIsNotNone(ticket.resolved_at)
        self.assertEqual(ticket.updates.count(), 2)

    def test_internal_update_does_not_count_response(self):
        ticket = self.make_ticket()
        services.add_update(ticket, '内部排查', is_internal=True, operator=self.admin)
        ticket.refresh_from_db()
        self.assertIsNone(ticket.first_response_at)

    def test_sla_escalation_and_cooldown(self):
        ticket = self.make_ticket()
        Request.objects.filter(pk=ticket.pk).update(
            due_response_at=timezone.now() - timedelta(hours=1))
        count = services.process_escalations()
        self.assertEqual(count, 1)
        ticket.refresh_from_db()
        self.assertEqual(ticket.escalation_level, 1)
        self.assertEqual(RequestEscalation.objects.filter(request=ticket).count(), 1)
        self.assertEqual(services.process_escalations(), 0)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Request.Status.NEW)

    def test_stats(self):
        self.make_ticket()
        self.make_ticket()
        stats = services.ticket_stats()
        self.assertEqual(stats['by_status']['new'], 2)


class RequestConversionTests(RequestBase):
    def test_email_ticket_is_idempotent(self):
        ticket, created = services.create_from_email(
            subject='发票抬头错误', body='请协助修改发票抬头', sender=self.admin.email,
            message_id='<mail-001@test.com>',
        )
        self.assertTrue(created)
        self.assertEqual(ticket.source, Request.Source.EMAIL)
        self.assertEqual(ticket.email_message_id, '<mail-001@test.com>')
        self.assertEqual(ticket.email_from, self.admin.email)
        self.assertEqual(ticket.requester, self.admin)
        self.assertEqual(ticket.request_type.code, 'EMAIL')
        again, created_again = services.create_from_email(
            subject='重复投递', sender=self.admin.email,
            message_id='<mail-001@test.com>',
        )
        self.assertFalse(created_again)
        self.assertEqual(again.pk, ticket.pk)

    def test_aftersale_to_ticket_and_back(self):
        order = self.make_order()
        aftersale = OrderAftersale.objects.create(
            order=order, user=self.plain, type='only_refund', amount=100,
            reason='商品破损',
        )
        ticket = services.create_from_aftersale(aftersale, operator=self.admin)
        self.assertEqual(ticket.source, Request.Source.AFTERSALE)
        self.assertEqual(ticket.aftersale_id, aftersale.pk)
        self.assertIn(order.order_number, ticket.summary)
        self.assertEqual(
            services.create_from_aftersale(aftersale, operator=self.admin).pk, ticket.pk)

        reverse_ticket = self.make_ticket(requester=self.plain)
        created = services.create_aftersale_from_request(
            reverse_ticket, order, aftersale_type='return_refund',
            amount=Decimal('120.00'), operator=self.admin,
        )
        self.assertEqual(created.order_id, order.pk)
        self.assertEqual(created.amount, Decimal('120.00'))
        self.assertEqual(created.type, 'return_refund')
        reverse_ticket.refresh_from_db()
        self.assertEqual(reverse_ticket.aftersale_id, created.pk)
        self.assertTrue(reverse_ticket.updates.filter(
            body__contains=f'已转售后单 #{created.pk}').exists())
        # 幂等：同一工单再次转售后返回原售后单
        self.assertEqual(services.create_aftersale_from_request(
            reverse_ticket, order, amount=Decimal('10')).pk, created.pk)

    def test_aftersale_amount_guard_and_unique_link(self):
        order = self.make_order()
        ticket = self.make_ticket(requester=self.plain)
        with self.assertRaisesMessage(ValueError, '退款金额不能超过订单实付金额'):
            services.create_aftersale_from_request(
                ticket, order, amount=Decimal('999.00'))
        aftersale = OrderAftersale.objects.create(
            order=order, user=self.plain, type='only_refund', amount=10, reason='测试')
        services.link_aftersale(ticket, aftersale)
        ticket.refresh_from_db()
        self.assertEqual(ticket.aftersale_id, aftersale.pk)
        other = self.make_ticket()
        with self.assertRaisesMessage(ValueError, '售后单已关联工单'):
            services.link_aftersale(other, aftersale)


class RequestAPITests(RequestBase):
    def test_permissions(self):
        client = self.api(self.plain_token)
        self.assertEqual(client.get('/api/request/tickets/').status_code, 403)
        self.assertEqual(client.get('/api/request/types/').status_code, 403)

    def test_ticket_flow_api(self):
        client = self.api()
        resp = client.post('/api/request/tickets/create/', {
            'request_type_id': self.type.pk, 'summary': '打印机故障',
            'priority': 'high',
        })
        self.assertEqual(resp.status_code, 201)
        ticket_id = resp.json()['id']
        resp = client.post(f'/api/request/tickets/{ticket_id}/updates/', {
            'body': '已派单'})
        self.assertEqual(resp.status_code, 201)
        resp = client.post(f'/api/request/tickets/{ticket_id}/resolve/', {
            'body': '已修复'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['status'], 'resolved')
        resp = client.post(f'/api/request/tickets/{ticket_id}/escalate/', {
            'reason': '客户催办'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['escalation_level'], 1)
        resp = client.post(f'/api/request/tickets/{ticket_id}/close/')
        self.assertEqual(resp.json()['status'], 'closed')
        resp = client.get('/api/request/tickets/stats/')
        self.assertEqual(resp.status_code, 200)

    def test_email_and_aftersale_conversion_api(self):
        client = self.api()
        resp = client.post('/api/request/tickets/from-email/', {
            'subject': 'API 邮件工单', 'body': '邮件正文', 'sender': 'sender@test.com',
            'message_id': '<api-mail-1@test.com>',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['source'], 'email')
        ticket_id = resp.data['id']
        again = client.post('/api/request/tickets/from-email/', {
            'subject': '重复投递', 'message_id': '<api-mail-1@test.com>',
        }, format='json')
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(again.data['id'], ticket_id)

        order = self.make_order(order_number='REQ-ORD-API-1')
        resp = client.post(f'/api/request/tickets/{ticket_id}/to-aftersale/', {
            'order_id': order.pk, 'type': 'only_refund', 'amount': '80.00',
            'reason': 'API 转售后',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        aftersale_id = resp.data['aftersale']
        self.assertEqual(resp.data['status'], 'pending')
        self.assertEqual(resp.data['ticket']['aftersale'], aftersale_id)

        resp = client.post('/api/request/tickets/from-aftersale/', {
            'aftersale_id': aftersale_id,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['id'], ticket_id)

        denied = self.api(self.plain_token).post('/api/request/tickets/from-email/', {
            'subject': '越权邮件',
        }, format='json')
        self.assertEqual(denied.status_code, 403)
