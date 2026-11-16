"""绩效与 SLA（M4-9，对标 Compiere PA_Goal / PA_Measure / PA_Ratio / PA_Benchmark /
PA_Achievement / PA_Report / PA_SLA_*）。

- `Measure`：指标定义（手工/工单解决数/工单 SLA/薪资/销售发票金额）；
- `Goal`：目标（指标 + 目标值 + 方向 + 权重）；
- `Ratio`/`Benchmark`：比率与基准；
- `Achievement`：期间指标实际值（Celery 计算）；
- `PerfReport`/`PerfReportLine`：绩效报表与达成率；
- `SLACriteria`/`SLAGoal`/`SLAMeasure`：服务级别度量（与 request 联动）。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models


class Measure(models.Model):
    """指标（对标 PA_Measure）。"""

    class CalcType(models.TextChoices):
        MANUAL = 'manual', '手工录入'
        REQUEST_RESOLVED = 'request_resolved', '工单解决数'
        REQUEST_SLA = 'request_sla', '工单解决 SLA 达成率(%)'
        PAYROLL_NET = 'payroll_net', '薪资实发合计'
        SALES_INVOICE_AMOUNT = 'sales_invoice_amount', '销售发票金额'

    code = models.CharField(max_length=50, unique=True, verbose_name='指标编码')
    name = models.CharField(max_length=100, verbose_name='指标名称')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    calc_type = models.CharField(
        max_length=40, choices=CalcType.choices, default=CalcType.MANUAL,
        verbose_name='计算方式',
    )
    unit = models.CharField(max_length=20, blank=True, default='', verbose_name='单位')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '绩效指标'
        verbose_name_plural = '绩效指标'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Goal(models.Model):
    """目标（对标 PA_Goal）：指标 + 目标值。"""

    class Direction(models.TextChoices):
        UP = 'up', '越高越好'
        DOWN = 'down', '越低越好'

    code = models.CharField(max_length=50, unique=True, verbose_name='目标编码')
    name = models.CharField(max_length=100, verbose_name='目标名称')
    measure = models.ForeignKey(
        Measure, on_delete=models.PROTECT, related_name='goals', verbose_name='指标',
    )
    target_value = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='目标值',
    )
    direction = models.CharField(
        max_length=10, choices=Direction.choices, default=Direction.UP,
        verbose_name='方向',
    )
    weight = models.DecimalField(
        max_digits=6, decimal_places=2, default=1, verbose_name='权重',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '绩效目标'
        verbose_name_plural = '绩效目标'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Ratio(models.Model):
    """比率（对标 PA_Ratio）：分子/分母指标。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='比率编码')
    name = models.CharField(max_length=100, verbose_name='比率名称')
    numerator = models.ForeignKey(
        Measure, on_delete=models.PROTECT, related_name='ratio_numerators',
        verbose_name='分子指标',
    )
    denominator = models.ForeignKey(
        Measure, on_delete=models.PROTECT, related_name='ratio_denominators',
        verbose_name='分母指标',
    )
    multiplier = models.DecimalField(
        max_digits=10, decimal_places=4, default=1, verbose_name='倍数',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '绩效比率'
        verbose_name_plural = '绩效比率'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Benchmark(models.Model):
    """基准（对标 PA_Benchmark）。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='基准编码')
    name = models.CharField(max_length=100, verbose_name='基准名称')
    measure = models.ForeignKey(
        Measure, on_delete=models.CASCADE, related_name='benchmarks', verbose_name='指标',
    )
    target_value = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='基准值',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '绩效基准'
        verbose_name_plural = '绩效基准'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Achievement(models.Model):
    """期间指标实际值（对标 PA_Achievement）。"""

    measure = models.ForeignKey(
        Measure, on_delete=models.CASCADE, related_name='achievements', verbose_name='指标',
    )
    period = models.CharField(max_length=6, verbose_name='期间(YYYYMM)')
    value = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='实际值')
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '绩效达成'
        verbose_name_plural = '绩效达成'
        ordering = ['-period', 'measure_id']
        constraints = [
            models.UniqueConstraint(
                fields=['measure', 'period'], name='uniq_achievement_measure_period'),
        ]

    def __str__(self):
        return f'{self.measure.code}@{self.period}={self.value}'


class PerfReport(models.Model):
    """绩效报表（对标 PA_Report）。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        COMPLETED = 'completed', '已完成'

    code = models.CharField(max_length=50, unique=True, verbose_name='报表编号')
    name = models.CharField(max_length=100, verbose_name='报表名称')
    period = models.CharField(max_length=6, verbose_name='期间(YYYYMM)')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    total_score = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, verbose_name='综合得分',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='perf_reports_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '绩效报表'
        verbose_name_plural = '绩效报表'
        ordering = ['-period', '-id']

    def __str__(self):
        return f'{self.code}（{self.period}）'


class PerfReportLine(models.Model):
    report = models.ForeignKey(
        PerfReport, on_delete=models.CASCADE, related_name='lines', verbose_name='报表',
    )
    goal = models.ForeignKey(
        Goal, on_delete=models.PROTECT, related_name='report_lines', verbose_name='目标',
    )
    target_value = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='目标值',
    )
    actual_value = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='实际值',
    )
    score = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='得分')
    weight = models.DecimalField(max_digits=6, decimal_places=2, default=1, verbose_name='权重')

    class Meta:
        verbose_name = '绩效报表行'
        verbose_name_plural = '绩效报表行'
        ordering = ['id']

    def __str__(self):
        return f'{self.goal.code}:{self.score}'


class SLACriteria(models.Model):
    """SLA 标准（对标 PA_SLA_Criteria）：响应/解决时限与目标达成率。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='标准编码')
    name = models.CharField(max_length=100, verbose_name='标准名称')
    response_hours = models.PositiveIntegerField(default=4, verbose_name='响应时限(小时)')
    resolve_hours = models.PositiveIntegerField(default=48, verbose_name='解决时限(小时)')
    target_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=95, verbose_name='目标达成率(%)',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'SLA 标准'
        verbose_name_plural = 'SLA 标准'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class SLAGoal(models.Model):
    """SLA 目标（对标 PA_SLA_Goal）：标准 × 工单类型。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='SLA 目标编码')
    name = models.CharField(max_length=100, verbose_name='SLA 目标名称')
    criteria = models.ForeignKey(
        SLACriteria, on_delete=models.PROTECT, related_name='goals',
        verbose_name='SLA 标准',
    )
    request_type = models.ForeignKey(
        'request.RequestType', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sla_goals', verbose_name='工单类型',
    )
    target_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=95, verbose_name='目标达成率(%)',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'SLA 目标'
        verbose_name_plural = 'SLA 目标'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class SLAMeasure(models.Model):
    """SLA 期间度量（对标 PA_SLA_Measure）。"""

    goal = models.ForeignKey(
        SLAGoal, on_delete=models.CASCADE, related_name='measures', verbose_name='SLA 目标',
    )
    period = models.CharField(max_length=6, verbose_name='期间(YYYYMM)')
    total_count = models.PositiveIntegerField(default=0, verbose_name='工单数')
    within_count = models.PositiveIntegerField(default=0, verbose_name='达标数')
    compliance_rate = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, verbose_name='达成率(%)',
    )
    achieved = models.BooleanField(default=False, verbose_name='是否达标')
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'SLA 度量'
        verbose_name_plural = 'SLA 度量'
        ordering = ['-period', 'goal_id']
        constraints = [
            models.UniqueConstraint(
                fields=['goal', 'period'], name='uniq_sla_goal_period'),
        ]

    def __str__(self):
        return f'{self.goal.code}@{self.period}={self.compliance_rate}%'
