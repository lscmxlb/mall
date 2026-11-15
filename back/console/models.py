"""控制平面（平台控制台）模型。

`ControlOperationLog` 是 `/console/` 请求的审计落点：控制库独立表，
与租户平面 audit.OperationLog 同构但互不混写（TenantRoutingMiddleware
把默认连接切到 control 时，平台操作的审计不再需要暂停）。
"""
from audit.models import OperationLogBase
from django.db import models


class ControlOperationLog(OperationLogBase):
    """平台操作日志（仅控制库，经 CONTROL_APP_LABELS 路由）。"""

    class Meta(OperationLogBase.Meta):
        verbose_name = '平台操作日志'
        verbose_name_plural = '平台操作日志'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
        ]