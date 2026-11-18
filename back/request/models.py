"""请求工单与 SLA（M4-8，对标 Compiere R_Request / R_RequestType / R_RequestUpdate）。

- `RequestType`：类型 + 响应/解决时限 + 升级对象；
- `Request`：工单主表（优先级/状态/负责人/SLA 到期/升级级别）；
- `RequestUpdate`：处理记录（首条回复记 SLA 响应完成）；
- `RequestEscalation`：升级事件（ECR）。
与商城售后 `orders.OrderAftersale` 互转：售后是交易逆向，工单是服务请求。
"""
from django.conf import settings
from django.db import models

from roles.data_scope import scoped_manager


class RequestType(models.Model):
    """工单类型（对标 R_RequestType）：SLA 时限与升级策略。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='类型编码')
    name = models.CharField(max_length=100, verbose_name='类型名称')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    response_hours = models.PositiveIntegerField(default=4, verbose_name='响应时限(小时)')
    resolve_hours = models.PositiveIntegerField(default=48, verbose_name='解决时限(小时)')
    auto_escalate = models.BooleanField(default=True, verbose_name='超时自动升级')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '工单类型'
        verbose_name_plural = '工单类型'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Request(models.Model):
    """服务请求工单（对标 R_Request）。"""

    class Priority(models.TextChoices):
        LOW = 'low', '低'
        NORMAL = 'normal', '普通'
        HIGH = 'high', '高'
        URGENT = 'urgent', '紧急'

    class Status(models.TextChoices):
        NEW = 'new', '新建'
        IN_PROGRESS = 'in_progress', '处理中'
        RESOLVED = 'resolved', '已解决'
        CLOSED = 'closed', '已关闭'
        CANCELLED = 'cancelled', '已取消'

    class Source(models.TextChoices):
        WEB = 'web', '人工/网页'
        EMAIL = 'email', '邮件'
        AFTERSALE = 'aftersale', '售后'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='工单编号')
    request_type = models.ForeignKey(
        RequestType, on_delete=models.PROTECT, related_name='requests',
        verbose_name='工单类型',
    )
    summary = models.CharField(max_length=200, verbose_name='标题')
    description = models.TextField(blank=True, default='', verbose_name='描述')
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.NORMAL,
        verbose_name='优先级',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEW, verbose_name='状态',
    )
    source = models.CharField(
        max_length=20, choices=Source.choices, default=Source.WEB,
        verbose_name='来源',
    )
    email_from = models.CharField(
        max_length=255, blank=True, default='', verbose_name='邮件发件人',
    )
    email_message_id = models.CharField(
        max_length=255, blank=True, default='', db_index=True,
        verbose_name='邮件 Message-ID',
    )
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests_raised', verbose_name='申请人',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests_assigned', verbose_name='负责人',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests', verbose_name='往来单位',
    )
    aftersale = models.OneToOneField(
        'orders.OrderAftersale', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='request_ticket', verbose_name='关联售后单',
    )
    due_response_at = models.DateTimeField(null=True, blank=True, verbose_name='响应截止')
    due_resolve_at = models.DateTimeField(null=True, blank=True, verbose_name='解决截止')
    first_response_at = models.DateTimeField(null=True, blank=True, verbose_name='首次响应')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='解决时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    escalation_level = models.PositiveSmallIntegerField(default=0, verbose_name='升级级别')
    last_escalated_at = models.DateTimeField(null=True, blank=True, verbose_name='最近升级')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requests_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '服务工单'
        verbose_name_plural = '服务工单'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['due_resolve_at']),
        ]

    def __str__(self):
        return f'{self.code} {self.summary}'

    @property
    def is_closed(self):
        return self.status in (self.Status.CLOSED, self.Status.CANCELLED)

    @property
    def is_overdue_response(self):
        if self.first_response_at or self.is_closed or self.due_response_at is None:
            return False
        from django.utils import timezone

        return self.due_response_at < timezone.now()

    @property
    def is_overdue_resolve(self):
        if self.resolved_at or self.is_closed or self.due_resolve_at is None:
            return False
        from django.utils import timezone

        return self.due_resolve_at < timezone.now()


class RequestUpdate(models.Model):
    """工单处理记录（对标 R_RequestUpdate）。"""

    request = models.ForeignKey(
        Request, on_delete=models.CASCADE, related_name='updates',
        verbose_name='工单',
    )
    body = models.TextField(verbose_name='内容')
    is_internal = models.BooleanField(default=False, verbose_name='内部记录')
    is_escalation = models.BooleanField(default=False, verbose_name='升级记录')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='request_updates', verbose_name='记录人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '工单处理记录'
        verbose_name_plural = '工单处理记录'
        ordering = ['id']

    def __str__(self):
        return f'{self.request.code}:{self.pk}'


class RequestEscalation(models.Model):
    """工单升级事件（ECR）。"""

    request = models.ForeignKey(
        Request, on_delete=models.CASCADE, related_name='escalations',
        verbose_name='工单',
    )
    level = models.PositiveSmallIntegerField(default=1, verbose_name='升级级别')
    reason = models.CharField(max_length=300, verbose_name='升级原因')
    escalated_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='request_escalations', verbose_name='升级至',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='request_escalations_created', verbose_name='操作人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '工单升级'
        verbose_name_plural = '工单升级'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.request.code} L{self.level}'
