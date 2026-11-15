from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
import logging

logger = logging.getLogger(__name__)


class OperationLogBase(models.Model):
    """审计日志字段基类：租户平面 OperationLog 与控制平面 ControlOperationLog 同构。

    /console/ 请求的平台操作写控制库 `console_controloperationlog`；
    其余请求写租户库 `audit_operationlog`。两者的 changes 语义一致。
    """

    # 动作类型选择
    ACTION_CHOICES = [
        ('CREATE', '创建'),
        ('UPDATE', '更新'),
        ('DELETE', '删除'),
        ('LOGIN', '登录'),
        ('LOGOUT', '登出'),
        ('APPROVE', '审批通过'),
        ('REJECT', '审批驳回'),
        ('SUBMIT', '提交审批'),
    ]

    # 日志级别选择
    LEVEL_CHOICES = [
        ('INFO', '信息'),
        ('WARNING', '警告'),
        ('ERROR', '错误'),
        ('AUDIT', '审计'),
    ]

    # 分类选择
    CATEGORY_CHOICES = [
        ('login', '登录认证'),
        ('data_op', '数据操作'),
        ('system', '系统操作'),
        ('workflow', '工作流'),
        ('security', '安全审计'),
    ]

    # 核心字段 - 所有字段都允许为空以避免数据库约束错误
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='操作用户'
    )
    timestamp = models.DateTimeField(
        auto_now_add=True,
        verbose_name='操作时间'
    )
    ip_address = models.GenericIPAddressField(
        verbose_name='IP地址',
        null=True,
        blank=True
    )
    user_agent = models.TextField(
        verbose_name='用户代理',
        null=True,
        blank=True
    )

    # 操作对象关联
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='操作对象类型'
    )
    object_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='操作对象ID'
    )
    content_object = GenericForeignKey('content_type', 'object_id')

    # 操作详情
    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES,
        verbose_name='操作类型'
    )
    description = models.TextField(
        verbose_name='操作描述',
        null=True,
        blank=True
    )
    changes = models.JSONField(
        null=True,
        blank=True,
        verbose_name='变更数据'
    )
    level = models.CharField(
        max_length=10,
        choices=LEVEL_CHOICES,
        default='AUDIT',
        verbose_name='日志级别'
    )
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        verbose_name='日志分类'
    )

    class Meta:
        abstract = True
        ordering = ['-timestamp']

    def __str__(self):
        username = self.user.username if self.user else 'Anonymous'
        return f'{username} - {self.action} - {self.timestamp}'

    def save(self, *args, **kwargs):
        """重写save方法，添加额外的安全检查"""
        try:
            super().save(*args, **kwargs)
        except Exception as e:
            logger.error(f"Failed to save {type(self).__name__}: {e}")
            # 不抛出异常，避免影响主业务流程
            pass


class OperationLog(OperationLogBase):
    """操作日志模型（租户平面）"""

    class Meta(OperationLogBase.Meta):
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
            models.Index(fields=['category', '-timestamp']),
            models.Index(fields=['ip_address', '-timestamp']),
        ]
