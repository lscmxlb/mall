"""M4-13 告警规则与通知：SQL 校验/命中/去重/确认关闭/接收人/API。"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import services
from .models import Alert, AlertRecipient, AlertRule

User = get_user_model()

HIT_SQL = 'SELECT 1 AS one'
MISS_SQL = 'SELECT 1 AS one WHERE 1=0'


class AlertBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('alert_admin', 'al@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('alert_user', 'al2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_rule(self, code='TEST_RULE', sql_text=HIT_SQL, **kwargs):
        defaults = {
            'name': '测试告警规则', 'sql_text': sql_text,
            'severity': AlertRule.Severity.WARNING, 'dedup_minutes': 60,
        }
        defaults.update(kwargs)
        return AlertRule.objects.create(code=code, **defaults)


class SqlValidationTests(AlertBase):
    def test_validate_sql_rules(self):
        self.assertEqual(services.validate_sql(' SELECT 1 ; '), 'SELECT 1')
        for bad in ('', 'UPDATE t SET a=1', 'DELETE FROM t', 'SELECT 1; SELECT 2',
                    'WITH x AS (SELECT 1) INSERT INTO t SELECT * FROM x'):
            with self.assertRaises(ValueError, msg=bad):
                services.validate_sql(bad)

    def test_execute_sql_returns_dicts(self):
        rows = services.execute_sql('SELECT 1 AS one, \'x\' AS two')
        self.assertEqual(rows, [{'one': 1, 'two': 'x'}])


class RuleExecutionTests(AlertBase):
    def test_hit_creates_alert_and_updates_rule(self):
        rule = self.make_rule()
        alert = services.run_rule(rule)
        self.assertIsNotNone(alert)
        self.assertEqual(alert.status, Alert.Status.OPEN)
        self.assertEqual(alert.severity, AlertRule.Severity.WARNING)
        rule.refresh_from_db()
        self.assertEqual(rule.last_count, 1)
        self.assertIsNotNone(rule.last_run_at)

    def test_miss_creates_nothing(self):
        rule = self.make_rule(sql_text=MISS_SQL)
        self.assertIsNone(services.run_rule(rule))
        self.assertEqual(Alert.objects.count(), 0)

    def test_inactive_rule_skipped(self):
        rule = self.make_rule(is_active=False)
        self.assertIsNone(services.run_rule(rule))

    def test_dedup_increments_occurrence(self):
        rule = self.make_rule()
        first = services.run_rule(rule)
        second = services.run_rule(rule)
        self.assertEqual(first.pk, second.pk)
        second.refresh_from_db()
        self.assertEqual(second.occurrence_count, 2)
        self.assertEqual(Alert.objects.count(), 1)

    def test_new_alert_after_close_and_run_all(self):
        rule = self.make_rule()
        first = services.run_rule(rule)
        services.close_alert(first)
        second = services.run_rule(rule)
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(services.run_all_rules(), 1)

    def test_message_template(self):
        rule = self.make_rule(message_template='命中 {count} 行，首行 one={one}')
        alert = services.run_rule(rule)
        self.assertEqual(alert.message, '命中 1 行，首行 one=1')


class AlertLifecycleTests(AlertBase):
    def test_acknowledge_and_close(self):
        alert = services.run_rule(self.make_rule())
        services.acknowledge_alert(alert, self.admin)
        alert.refresh_from_db()
        self.assertEqual(alert.status, Alert.Status.ACKNOWLEDGED)
        self.assertEqual(alert.acknowledged_by, self.admin)
        services.close_alert(alert, self.admin)
        alert.refresh_from_db()
        self.assertEqual(alert.status, Alert.Status.CLOSED)
        self.assertIsNotNone(alert.closed_at)
        with self.assertRaises(ValueError):
            services.acknowledge_alert(alert, self.admin)

    def test_recipient_validation(self):
        rule = self.make_rule()
        with self.assertRaises(ValueError):
            services.add_recipient(rule, channel=AlertRecipient.Channel.WEB)
        with self.assertRaises(ValueError):
            services.add_recipient(rule, channel=AlertRecipient.Channel.EMAIL)
        with self.assertRaises(ValueError):
            services.add_recipient(rule, channel='wechat')
        web = services.add_recipient(
            rule, channel=AlertRecipient.Channel.WEB, user=self.admin)
        email = services.add_recipient(
            rule, channel=AlertRecipient.Channel.EMAIL, target='ops@test.com')
        self.assertEqual(web.user, self.admin)
        self.assertEqual(email.target, 'ops@test.com')

    def test_stats(self):
        services.run_rule(self.make_rule())
        stats = services.alert_stats()
        self.assertEqual(stats['rules'], 1)
        self.assertEqual(stats['open'], 1)
        self.assertEqual(stats['by_severity'].get('warning'), 1)


class AlertApiTests(AlertBase):
    def test_permission_and_flow(self):
        self.assertEqual(
            self.api(self.plain_token).get('/api/alerts/rules/').status_code, 403)
        client = self.api()
        created = client.post('/api/alerts/rules/create/', {
            'code': 'api_rule', 'name': 'API 规则', 'sql_text': HIT_SQL,
            'severity': 'critical', 'dedup_minutes': 30,
            'message_template': '命中 {count} 行',
        }, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        rule_id = created.json()['id']
        self.assertEqual(created.json()['code'], 'API_RULE')

        bad = client.post('/api/alerts/rules/create/', {
            'code': 'bad_rule', 'name': '非法', 'sql_text': 'DELETE FROM auth_user',
        }, format='json')
        self.assertEqual(bad.status_code, 400)

        recipient = client.post(f'/api/alerts/rules/{rule_id}/recipients/', {
            'channel': 'web', 'user_id': self.admin.id,
        }, format='json')
        self.assertEqual(recipient.status_code, 201, recipient.content)
        recipient_id = recipient.json()['id']

        run = client.post(f'/api/alerts/rules/{rule_id}/run/', {}, format='json')
        self.assertEqual(run.status_code, 200, run.content)
        alert_id = run.json()['alert']['id']
        self.assertEqual(run.json()['last_count'], 1)

        listing = client.get('/api/alerts/alerts/')
        self.assertEqual(listing.json()['count'], 1)

        ack = client.post(f'/api/alerts/alerts/{alert_id}/acknowledge/', {}, format='json')
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(ack.json()['status'], 'acknowledged')

        closed = client.post(f'/api/alerts/alerts/{alert_id}/close/', {}, format='json')
        self.assertEqual(closed.json()['status'], 'closed')

        stats = client.get('/api/alerts/stats/')
        self.assertEqual(stats.json()['closed'], 1)

        run_all = client.post('/api/alerts/run-all/', {}, format='json')
        self.assertEqual(run_all.status_code, 200)

        deleted = client.delete(f'/api/alerts/recipients/{recipient_id}/')
        self.assertEqual(deleted.status_code, 200)
        # 关闭后 run-all 再命中生成第二条
        self.assertEqual(Alert.objects.count(), 2)
