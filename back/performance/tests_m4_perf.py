"""M4-9 绩效与 SLA：指标计算 / 报表评分 / SLA 度量 / API。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from request import services as request_services
from request.models import Request, RequestType

from . import services
from .models import (
    Achievement,
    Goal,
    Measure,
    PerfReport,
    SLACriteria,
    SLAGoal,
    SLAMeasure,
)

User = get_user_model()


class PerfBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('perf_admin', 'p@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('perf_user', 'p2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.request_type = RequestType.objects.filter(code='IT').first()
        if cls.request_type is None:
            cls.request_type = request_services.create_request_type(
                code='IT', name='IT 支持', response_hours=4, resolve_hours=48)
        cls.period = timezone.localdate().strftime('%Y%m')

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_ticket(self, resolved_hours=1, summary='无法登录'):
        ticket = request_services.create_request(
            request_type=self.request_type, summary=summary, operator=self.admin)
        now = timezone.now()
        Request.objects.filter(pk=ticket.pk).update(
            status=Request.Status.RESOLVED,
            created_at=now - timedelta(hours=resolved_hours),
            resolved_at=now - timedelta(hours=1),
        )
        return ticket


class MeasureServiceTests(PerfBase):
    def test_manual_measure(self):
        measure = services.create_measure(code='csat', name='满意度', unit='分')
        services.set_manual_achievement(measure, self.period, Decimal('88'))
        self.assertEqual(
            Achievement.objects.get(measure=measure, period=self.period).value,
            Decimal('88'))
        self.assertEqual(services.compute_achievements(self.period), 0)

    def test_request_resolved_measure(self):
        self.make_ticket(summary='A')
        self.make_ticket(summary='B')
        measure = services.create_measure(
            code='resolved', name='解决工单数',
            calc_type=Measure.CalcType.REQUEST_RESOLVED)
        self.assertEqual(services.compute_measure(measure, self.period), Decimal('2'))

    def test_period_format_validation(self):
        with self.assertRaises(ValueError):
            services.period_range('2026-11')


class ReportServiceTests(PerfBase):
    def test_report_scoring_and_complete(self):
        m1 = services.create_measure(
            code='resolved', name='解决工单数',
            calc_type=Measure.CalcType.REQUEST_RESOLVED)
        m2 = services.create_measure(
            code='sla', name='SLA 符合率', calc_type=Measure.CalcType.REQUEST_SLA)
        self.make_ticket(summary='A')
        self.make_ticket(summary='B')
        services.create_goal(code='G1', name='解决数', measure=m1, target_value=2,
                             direction=Goal.Direction.UP, weight=2)
        services.create_goal(code='G2', name='符合率', measure=m2, target_value=90,
                             direction=Goal.Direction.UP, weight=1)
        services.compute_achievements(self.period)
        report = services.create_report(self.period, operator=self.admin)
        self.assertEqual(report.lines.count(), 2)
        # 达成 2/2 => 100，SLA 2/2 => 100，综合 100
        self.assertEqual(report.total_score, Decimal('100.00'))
        services.complete_report(report, operator=self.admin)
        report.refresh_from_db()
        self.assertEqual(report.status, PerfReport.Status.COMPLETED)
        with self.assertRaises(ValueError):
            services.delete_report(report)

    def test_down_direction_score(self):
        measure = services.create_measure(code='cost', name='成本')
        goal = services.create_goal(
            code='G3', name='成本控制', measure=measure, target_value=100,
            direction=Goal.Direction.DOWN)
        self.assertEqual(services._score(goal, Decimal('80')), Decimal('100.00'))
        self.assertEqual(services._score(goal, Decimal('200')), Decimal('50.00'))


class SLAMeasureTests(PerfBase):
    def test_compliance_rate(self):
        criteria = SLACriteria.objects.filter(code='STANDARD').first()
        if criteria is None:
            criteria = services.create_sla_criteria(
                code='STANDARD', name='标准服务', resolve_hours=48)
        goal = services.create_sla_goal(
            code='SLA-STD', name='标准 SLA', criteria=criteria,
            target_percent=95)
        self.make_ticket(resolved_hours=1, summary='快')
        self.make_ticket(resolved_hours=60, summary='慢')
        count = services.calc_sla_measures(self.period)
        self.assertGreaterEqual(count, 1)
        row = SLAMeasure.objects.get(goal=goal, period=self.period)
        self.assertEqual(row.total_count, 2)
        self.assertEqual(row.within_count, 1)
        self.assertEqual(row.compliance_rate, Decimal('50.00'))
        self.assertFalse(row.achieved)


class PerfApiTests(PerfBase):
    def test_permission_and_flow(self):
        measure = services.create_measure(
            code='resolved', name='解决工单数',
            calc_type=Measure.CalcType.REQUEST_RESOLVED)
        services.create_goal(code='G1', name='解决数', measure=measure, target_value=1)

        denied = self.api(self.plain_token).get('/api/performance/reports/')
        self.assertEqual(denied.status_code, 403)

        client = self.api()
        created = client.post(
            '/api/performance/measures/create/',
            {'code': 'csat', 'name': '满意度', 'calc_type': 'manual', 'unit': '分'},
            format='json')
        self.assertEqual(created.status_code, 201, created.data)

        manual = client.post(
            '/api/performance/achievements/',
            {'measure_id': created.data['id'], 'period': self.period, 'value': '90'},
            format='json')
        self.assertEqual(manual.status_code, 201, manual.data)

        computed = client.post(
            '/api/performance/achievements/', {'period': self.period}, format='json')
        self.assertEqual(computed.status_code, 200, computed.data)
        self.assertEqual(computed.data['computed'], 1)

        report = client.post(
            '/api/performance/reports/create/', {'period': self.period}, format='json')
        self.assertEqual(report.status_code, 201, report.data)
        self.assertEqual(len(report.data['lines']), 1)

        completed = client.post(
            f"/api/performance/reports/{report.data['id']}/complete/")
        self.assertEqual(completed.status_code, 200, completed.data)

        stats = client.get(f'/api/performance/stats/?period={self.period}')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data['period'], self.period)
