"""告警服务（M4-13）：SQL 规则校验/执行/去重/确认/关闭。"""
import hashlib
import json
import re
from datetime import timedelta
from decimal import Decimal

from django.db import connection
from django.utils import timezone

from .models import Alert, AlertRecipient, AlertRule

FORBIDDEN = re.compile(
    r'\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|copy|call|do|'
    r'vacuum|analyze|attach|detach|pragma)\b',
    re.IGNORECASE,
)
MAX_ROWS = 50


def validate_sql(sql_text):
    sql = (sql_text or '').strip().rstrip(';').strip()
    if not sql:
        raise ValueError('SQL 不能为空')
    lowered = sql.lower()
    if not (lowered.startswith('select') or lowered.startswith('with')):
        raise ValueError('仅允许 SELECT 查询')
    if ';' in sql:
        raise ValueError('不允许多条 SQL')
    if FORBIDDEN.search(sql):
        raise ValueError('SQL 含不允许的关键字')
    return sql


def _json_default(value):
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def execute_sql(sql_text):
    """执行只读查询，返回最多 MAX_ROWS 行（dict）。"""
    sql = validate_sql(sql_text)
    with connection.cursor() as cursor:
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description] if cursor.description else []
        rows = cursor.fetchmany(MAX_ROWS)
    return [dict(zip(columns, row)) for row in rows]


def _rule_message(rule, rows):
    first = rows[0] if rows else {}
    if rule.message_template:
        try:
            return rule.message_template.format(count=len(rows), **first)[:500]
        except (KeyError, IndexError, ValueError):
            pass
    return f'{rule.name}：命中 {len(rows)} 行'[:500]


def _dedup_key(rule, payload):
    return hashlib.sha256(f'{rule.code}|{payload}'.encode()).hexdigest()


def run_rule(rule):
    """执行规则；命中则生成/累加告警。返回 Alert 或 None。"""
    if not rule.is_active:
        return None
    rows = execute_sql(rule.sql_text)
    now = timezone.now()
    AlertRule.objects.filter(pk=rule.pk).update(last_run_at=now, last_count=len(rows))
    rule.last_run_at = now
    rule.last_count = len(rows)
    if not rows:
        return None
    payload = json.dumps(rows[:10], ensure_ascii=False, default=_json_default)
    key = _dedup_key(rule, payload)
    window_start = now - timedelta(minutes=rule.dedup_minutes or 0)
    existing = Alert.objects.filter(
        rule=rule, dedup_key=key, status__in=[Alert.Status.OPEN, Alert.Status.ACKNOWLEDGED],
        triggered_at__gte=window_start,
    ).first()
    if existing is not None:
        existing.occurrence_count += 1
        existing.message = _rule_message(rule, rows)
        existing.payload = payload
        existing.save(update_fields=['occurrence_count', 'message', 'payload'])
        return existing
    return Alert.objects.create(
        rule=rule, severity=rule.severity, message=_rule_message(rule, rows),
        payload=payload, dedup_key=key,
    )


def run_all_rules():
    count = 0
    for rule in AlertRule.objects.filter(is_active=True):
        if run_rule(rule) is not None:
            count += 1
    return count


def acknowledge_alert(alert, user):
    if alert.status == Alert.Status.CLOSED:
        raise ValueError('告警已关闭')
    alert.status = Alert.Status.ACKNOWLEDGED
    alert.acknowledged_by = user if getattr(user, 'pk', None) else None
    alert.acknowledged_at = timezone.now()
    alert.save(update_fields=[
        'status', 'acknowledged_by', 'acknowledged_at'])
    return alert


def close_alert(alert, user=None):
    alert.status = Alert.Status.CLOSED
    alert.closed_at = timezone.now()
    if alert.acknowledged_at is None:
        alert.acknowledged_by = user if getattr(user, 'pk', None) else None
        alert.acknowledged_at = alert.closed_at
    alert.save(update_fields=[
        'status', 'closed_at', 'acknowledged_by', 'acknowledged_at'])
    return alert


def add_recipient(rule, *, channel=AlertRecipient.Channel.WEB, user=None, target=''):
    if channel not in AlertRecipient.Channel.values:
        raise ValueError('通知渠道不合法')
    if channel == AlertRecipient.Channel.WEB and user is None:
        raise ValueError('站内通知必须指定用户')
    if channel in (AlertRecipient.Channel.EMAIL, AlertRecipient.Channel.SMS) and not target:
        raise ValueError('邮件/短信通知必须填写目标地址')
    return AlertRecipient.objects.create(
        rule=rule, channel=channel, user=user, target=(target or '')[:200])


def alert_stats():
    from django.db.models import Count

    by_severity = {
        row['severity']: row['n']
        for row in Alert.objects.filter(status=Alert.Status.OPEN).values(
            'severity').annotate(n=Count('id'))
    }
    return {
        'rules': AlertRule.objects.filter(is_active=True).count(),
        'open': Alert.objects.filter(status=Alert.Status.OPEN).count(),
        'acknowledged': Alert.objects.filter(
            status=Alert.Status.ACKNOWLEDGED).count(),
        'closed': Alert.objects.filter(status=Alert.Status.CLOSED).count(),
        'by_severity': by_severity,
    }
