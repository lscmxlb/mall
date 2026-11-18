"""HR 人力薪资（M4-7，对标 Compiere C_Job / HR_Payroll）。

- `JobCategory`/`Job`/`JobAssignment`：职类/职位/任职与薪酬标准；
- `PayrollType`：薪资项（收入/扣减）；
- `Payroll`（DocumentModel，doc_type=payroll）+ `PayrollLine`/`PayrollLineItem`：
  按员工×期间×薪资项生成薪资单，完成后生成员工应付并过账。
员工主数据复用 `users`，不另建。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from common_doc.models import DocumentModel
from roles.data_scope import scoped_manager

MONEY = Decimal('0.01')


class JobCategory(models.Model):
    """职类（对标 C_JobCategory）。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='职类编码')
    name = models.CharField(max_length=100, verbose_name='职类名称')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '职类'
        verbose_name_plural = '职类'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Job(models.Model):
    """职位（对标 C_Job）。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='职位编码')
    name = models.CharField(max_length=100, verbose_name='职位名称')
    category = models.ForeignKey(
        JobCategory, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='jobs', verbose_name='职类',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '职位'
        verbose_name_plural = '职位'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class JobAssignment(models.Model):
    """任职（对标 C_JobAssignment）：员工×职位×起止日期与薪酬标准。"""

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='job_assignments', verbose_name='员工',
    )
    job = models.ForeignKey(
        Job, on_delete=models.PROTECT, related_name='assignments', verbose_name='职位',
    )
    start_date = models.DateField(verbose_name='任职开始')
    end_date = models.DateField(null=True, blank=True, verbose_name='任职结束')
    is_primary = models.BooleanField(default=True, verbose_name='主职')
    salary = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='月度基本工资',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '任职'
        verbose_name_plural = '任职'
        ordering = ['-start_date', '-id']
        indexes = [models.Index(fields=['employee', 'start_date'])]

    def __str__(self):
        return f'{self.employee_id}@{self.job.code}'


class PayrollType(models.Model):
    """薪资项（对标 HR_PayrollType）：收入/扣减，默认金额用于自动生成。"""

    class Type(models.TextChoices):
        EARNING = 'earning', '收入项'
        DEDUCTION = 'deduction', '扣减项'

    code = models.CharField(max_length=50, unique=True, verbose_name='薪资项编码')
    name = models.CharField(max_length=100, verbose_name='薪资项名称')
    type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.EARNING, verbose_name='类型',
    )
    default_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='默认金额',
    )
    taxable = models.BooleanField(default=True, verbose_name='计税')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '薪资项'
        verbose_name_plural = '薪资项'
        ordering = ['sort_order', 'code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Payroll(DocumentModel):
    """薪资单（doc_type=payroll）：期间×员工，完成后生成员工应付并过账。"""

    doc_type = 'payroll'
    approval_doc_type = 'payroll'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='薪资单号')
    period = models.CharField(max_length=6, verbose_name='薪资期间(YYYYMM)')
    doc_date = models.DateField(verbose_name='业务日期')
    total_gross = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='应发合计',
    )
    total_deduction = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='扣减合计',
    )
    total_net = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='实发合计',
    )
    line_count = models.PositiveIntegerField(default=0, verbose_name='员工数')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payrolls', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payrolls', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payrolls_created', verbose_name='创建人',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '薪资单'
        verbose_name_plural = '薪资单'
        ordering = ['-period', '-id']
        constraints = [
            models.UniqueConstraint(fields=['period'], name='uniq_payroll_period'),
        ]

    def __str__(self):
        return f'{self.code}（{self.period}）'

    def approval_context(self):
        return {'amount': str(self.total_net), 'period': self.period}

    def after_complete(self, operator=None, **ctx):
        from .services import apply_payroll

        apply_payroll(self, operator=operator)
        self.refresh_from_db()

    def after_reverse(self, operator=None, **ctx):
        from .services import reverse_payroll

        reverse_payroll(self, operator=operator)
        self.refresh_from_db()

    def after_void(self, operator=None, **ctx):
        from .services import release_payroll_payables

        release_payroll_payables(self)
        self.refresh_from_db()


class PayrollLine(models.Model):
    """薪资单员工行：基本工资 + 收入项 − 扣减项 = 实发。"""

    payroll = models.ForeignKey(
        Payroll, on_delete=models.CASCADE, related_name='lines', verbose_name='薪资单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='payroll_lines', verbose_name='员工',
    )
    job = models.ForeignKey(
        Job, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payroll_lines', verbose_name='职位',
    )
    base_salary = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='基本工资',
    )
    gross = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='应发')
    deductions = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='扣减',
    )
    net_pay = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='实发')
    payable = models.OneToOneField(
        'finance.Payable', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payroll_line', verbose_name='应付单',
    )

    class Meta:
        verbose_name = '薪资明细'
        verbose_name_plural = '薪资明细'
        ordering = ['line_no', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['payroll', 'employee'], name='uniq_payroll_employee'),
        ]

    def __str__(self):
        return f'{self.payroll.code} {self.employee_id} {self.net_pay}'


class PayrollLineItem(models.Model):
    """薪资明细项：薪资项与金额。"""

    line = models.ForeignKey(
        PayrollLine, on_delete=models.CASCADE, related_name='items', verbose_name='薪资明细',
    )
    payroll_type = models.ForeignKey(
        PayrollType, on_delete=models.PROTECT, related_name='items', verbose_name='薪资项',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='金额')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')

    class Meta:
        verbose_name = '薪资明细项'
        verbose_name_plural = '薪资明细项'
        ordering = ['id']

    def __str__(self):
        return f'{self.payroll_type.code}:{self.amount}'
