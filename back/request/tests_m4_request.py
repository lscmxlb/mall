"""M4-8 工单与 SLA：类型/工单/处理记录/升级。"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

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
