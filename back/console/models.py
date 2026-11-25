"""控制平面（平台控制台）模型。

`ControlOperationLog` 是 `/console/` 请求的审计落点：控制库独立表，
与租户平面 audit.OperationLog 同构但互不混写（TenantRoutingMiddleware
把默认连接切到 control 时，平台操作的审计不再需要暂停）。
"""
from audit.models import OperationLogBase
from django.conf import settings
from django.db import models


class ControlOperationLog(OperationLogBase):
    """平台操作日志（仅控制库，经 CONTROL_APP_LABELS 路由）。"""

    # 审计表在控制库、User 在租户库：用户删除时 Django 删除收集器会按
    # SET_NULL 向「当前库」回写该表（租户库无此表 → OperationalError）。
    # 审计留痕本就应保留原 user_id，故改为 DO_NOTHING 且不建跨库外键约束。
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.DO_NOTHING,
        null=True,
        blank=True,
        db_constraint=False,
        verbose_name='操作用户',
    )

    class Meta(OperationLogBase.Meta):
        verbose_name = '平台操作日志'
        verbose_name_plural = '平台操作日志'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
        ]

    def __str__(self):
        # 用户删除后 user_id 保留，FK 反查会抛 DoesNotExist，降级展示主键。
        try:
            username = self.user.username
        except Exception:
            username = f'user#{self.user_id}'
        return f'{username} - {self.action} - {self.timestamp}'