"""任务执行日志与幂等台账（控制平面，spec §10.4）。

幂等键 = (tenant, task, biz_type, biz_id, period)，唯一约束防重复执行；
超过最大重试次数置 dead（死信），供人工排查后重放。

告警域（M4-13）位于租户平面 app `alerting`，不复用本 app。
"""
import hashlib

from django.db import models


class TaskRunLog(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', '执行中'
        SUCCESS = 'success', '成功'
        FAILED = 'failed', '失败'
        DEAD = 'dead', '死信'

    idempotency_key = models.CharField(max_length=64, unique=True, verbose_name='幂等键')
    tenant_code = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='租户码')
    task_name = models.CharField(max_length=200, verbose_name='任务名')
    biz_type = models.CharField(max_length=64, blank=True, default='', verbose_name='业务类型')
    biz_id = models.CharField(max_length=64, blank=True, default='', verbose_name='业务ID')
    period = models.CharField(max_length=32, blank=True, default='', verbose_name='周期标识')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING, db_index=True, verbose_name='状态')
    attempt = models.PositiveIntegerField(default=1, verbose_name='尝试次数')
    output = models.TextField(blank=True, default='', verbose_name='执行结果')
    error = models.TextField(blank=True, default='', verbose_name='错误信息')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')
    duration_seconds = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True, verbose_name='耗时秒')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '任务执行日志'
        verbose_name_plural = '任务执行日志'
        ordering = ['-id']
        indexes = [models.Index(fields=['task_name', 'status'])]

    def __str__(self):
        return f'{self.task_name} [{self.tenant_code or "control"}] {self.status}'

    @staticmethod
    def build_key(tenant_code, task_name, biz_type='', biz_id='', period=''):
        raw = f'{tenant_code}|{task_name}|{biz_type}|{biz_id}|{period}'
        return hashlib.sha256(raw.encode()).hexdigest()
