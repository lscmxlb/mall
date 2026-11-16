"""告警域（M4-13，租户平面）：对标 Compiere AD_Alert / AD_AlertRule / AD_AlertRecipient。

规则为企业自定义只读 SQL；命中行生成告警，按 (规则, 命中数据) 在去重窗口内累加。
"""
from django.db import models


class AlertRule(models.Model):
    """SQL 告警规则：查询返回行即触发告警。"""

    class Severity(models.TextChoices):
        INFO = 'info', '提示'
        WARNING = 'warning', '警告'
        CRITICAL = 'critical', '严重'

    code = models.CharField(max_length=50, unique=True, verbose_name='规则编码')
    name = models.CharField(max_length=200, verbose_name='规则名称')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    sql_text = models.TextField(verbose_name='SQL（仅 SELECT）')
    severity = models.CharField(
        max_length=20, choices=Severity.choices, default=Severity.WARNING,
        verbose_name='级别',
    )
    message_template = models.CharField(
        max_length=300, blank=True, default='', verbose_name='消息模板',
    )
    dedup_minutes = models.PositiveIntegerField(default=60, verbose_name='去重窗口(分钟)')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    last_run_at = models.DateTimeField(null=True, blank=True, verbose_name='上次执行')
    last_count = models.PositiveIntegerField(default=0, verbose_name='上次命中行数')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '告警规则'
        verbose_name_plural = '告警规则'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class AlertRecipient(models.Model):
    """告警接收人（站内用户或外部邮箱/手机）。"""

    class Channel(models.TextChoices):
        WEB = 'web', '站内'
        EMAIL = 'email', '邮件'
        SMS = 'sms', '短信'

    rule = models.ForeignKey(
        AlertRule, on_delete=models.CASCADE, related_name='recipients', verbose_name='规则',
    )
    user = models.ForeignKey(
        'auth.User', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='alert_recipient_rows', verbose_name='用户',
    )
    channel = models.CharField(
        max_length=20, choices=Channel.choices, default=Channel.WEB, verbose_name='渠道',
    )
    target = models.CharField(
        max_length=200, blank=True, default='', verbose_name='邮箱/手机号',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '告警接收人'
        verbose_name_plural = '告警接收人'
        ordering = ['id']

    def __str__(self):
        return f'{self.rule_id}:{self.channel}'


class Alert(models.Model):
    """告警实例：规则命中后生成，可确认/关闭；按 dedup_key 去重。"""

    class Status(models.TextChoices):
        OPEN = 'open', '待处理'
        ACKNOWLEDGED = 'acknowledged', '已确认'
        CLOSED = 'closed', '已关闭'

    rule = models.ForeignKey(
        AlertRule, on_delete=models.CASCADE, related_name='alerts', verbose_name='规则',
    )
    severity = models.CharField(
        max_length=20, choices=AlertRule.Severity.choices, default=AlertRule.Severity.WARNING,
        verbose_name='级别',
    )
    message = models.CharField(max_length=500, verbose_name='告警内容')
    payload = models.TextField(blank=True, default='', verbose_name='命中数据')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    occurrence_count = models.PositiveIntegerField(default=1, verbose_name='累计触发次数')
    dedup_key = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='去重键',
    )
    triggered_at = models.DateTimeField(auto_now_add=True, verbose_name='触发时间')
    acknowledged_by = models.ForeignKey(
        'auth.User', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='alerts_acknowledged', verbose_name='确认人',
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')

    class Meta:
        verbose_name = '告警'
        verbose_name_plural = '告警'
        ordering = ['-triggered_at', '-id']
        indexes = [
            models.Index(fields=['status', 'severity'], name='idx_alert_status_sev'),
        ]

    def __str__(self):
        return f'{self.rule_id}:{self.message[:40]}'
