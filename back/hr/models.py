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
    """薪资单员工行：基本工资 + 收入项 − 扣减项 = 实发；含个税累计预扣。"""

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
    taxable_income = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='本月计税收入',
    )
    tax_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='本月代扣个税',
    )
    cumulative_taxable = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='累计应纳税所得额',
    )
    cumulative_tax = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='累计应纳个税',
    )
    special_deduction = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='本月专项附加扣除',
    )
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


# ---------------------------------------------------------------------------
# 考勤（班次/排班/打卡/请假/加班/月度汇总）
# ---------------------------------------------------------------------------


class Shift(models.Model):
    """班次：上下班时间、休息与迟到早退宽限；跨天班次（end_time <= start_time）。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='班次编码')
    name = models.CharField(max_length=100, verbose_name='班次名称')
    start_time = models.TimeField(verbose_name='上班时间')
    end_time = models.TimeField(verbose_name='下班时间')
    break_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='休息分钟')
    late_grace_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='迟到宽限')
    early_grace_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='早退宽限')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '班次'
        verbose_name_plural = '班次'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'

    @property
    def is_cross_day(self):
        return self.end_time <= self.start_time


class AttendanceRule(models.Model):
    """考勤规则：标准工作日/工时与加班倍数（全局取启用的一条）。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='规则编码')
    name = models.CharField(max_length=100, verbose_name='规则名称')
    standard_days = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('21.75'), verbose_name='月标准出勤天数',
    )
    daily_hours = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal('8'), verbose_name='日标准工时',
    )
    weekday_multiplier = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal('1.50'), verbose_name='工作日加班倍数',
    )
    weekend_multiplier = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal('2.00'), verbose_name='休息日加班倍数',
    )
    holiday_multiplier = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal('3.00'), verbose_name='法定节假日加班倍数',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '考勤规则'
        verbose_name_plural = '考勤规则'
        ordering = ['id']

    def __str__(self):
        return f'{self.code} {self.name}'


class Holiday(models.Model):
    """节假日/调休日历。"""

    class Kind(models.TextChoices):
        HOLIDAY = 'holiday', '法定节假日'
        WORKDAY = 'workday', '调休上班'

    date = models.DateField(unique=True, verbose_name='日期')
    name = models.CharField(max_length=100, verbose_name='名称')
    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.HOLIDAY, verbose_name='类型',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '节假日'
        verbose_name_plural = '节假日'
        ordering = ['date']

    def __str__(self):
        return f'{self.date} {self.name}'


class ShiftAssignment(models.Model):
    """排班：员工×日期×班次；班次为空表示休息。"""

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='shift_assignments', verbose_name='员工',
    )
    date = models.DateField(verbose_name='日期')
    shift = models.ForeignKey(
        Shift, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='assignments', verbose_name='班次',
    )
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '排班'
        verbose_name_plural = '排班'
        ordering = ['-date', 'employee_id']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'date'], name='uniq_shift_assignment_employee_date'),
        ]
        indexes = [models.Index(fields=['date'])]

    def __str__(self):
        return f'{self.employee_id}@{self.date}:{self.shift_id or "休息"}'


class AttendanceRecord(models.Model):
    """打卡记录：员工×日期，自动判定迟到/早退/缺卡/缺勤/请假/休息。"""

    class Status(models.TextChoices):
        NORMAL = 'normal', '正常'
        LATE = 'late', '迟到'
        EARLY = 'early', '早退'
        LATE_EARLY = 'late_early', '迟到早退'
        ABSENT = 'absent', '缺勤'
        LEAVE = 'leave', '请假'
        MISSING = 'missing', '缺卡'
        REST = 'rest', '休息'

    class Source(models.TextChoices):
        MANUAL = 'manual', '手工'
        IMPORT = 'import', '导入'
        DEVICE = 'device', '考勤机'

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='attendance_records', verbose_name='员工',
    )
    date = models.DateField(verbose_name='日期')
    shift = models.ForeignKey(
        Shift, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='records', verbose_name='班次',
    )
    check_in = models.DateTimeField(null=True, blank=True, verbose_name='上班打卡')
    check_out = models.DateTimeField(null=True, blank=True, verbose_name='下班打卡')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.REST, verbose_name='考勤状态',
    )
    late_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='迟到分钟')
    early_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='早退分钟')
    work_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='实际工时(分钟)')
    overtime_minutes = models.PositiveSmallIntegerField(default=0, verbose_name='延长工时(分钟)')
    source = models.CharField(
        max_length=20, choices=Source.choices, default=Source.MANUAL, verbose_name='来源',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '打卡记录'
        verbose_name_plural = '打卡记录'
        ordering = ['-date', 'employee_id']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'date'], name='uniq_attendance_employee_date'),
        ]
        indexes = [models.Index(fields=['date', 'status'])]

    def __str__(self):
        return f'{self.employee_id}@{self.date}:{self.status}'


class LeaveRequest(models.Model):
    """请假申请：草稿→已批准/已驳回/已取消。"""

    class LeaveType(models.TextChoices):
        ANNUAL = 'annual', '年假'
        SICK = 'sick', '病假'
        PERSONAL = 'personal', '事假'
        MARRIAGE = 'marriage', '婚假'
        MATERNITY = 'maternity', '产假/陪产假'
        BEREAVEMENT = 'bereavement', '丧假'
        OTHER = 'other', '其他'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        APPROVED = 'approved', '已批准'
        REJECTED = 'rejected', '已驳回'
        CANCELLED = 'cancelled', '已取消'

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='leave_requests', verbose_name='员工',
    )
    leave_type = models.CharField(
        max_length=20, choices=LeaveType.choices, default=LeaveType.PERSONAL,
        verbose_name='请假类型',
    )
    start_at = models.DateTimeField(verbose_name='开始时间')
    end_at = models.DateTimeField(verbose_name='结束时间')
    days = models.DecimalField(max_digits=5, decimal_places=1, default=0, verbose_name='请假天数')
    reason = models.CharField(max_length=300, blank=True, default='', verbose_name='事由')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leave_requests_approved', verbose_name='审批人',
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '请假申请'
        verbose_name_plural = '请假申请'
        ordering = ['-start_at', '-id']
        indexes = [models.Index(fields=['employee', 'start_at'])]

    def __str__(self):
        return f'{self.employee_id} {self.get_leave_type_display()} {self.days}天'


class OvertimeRequest(models.Model):
    """加班申请：按工作日/休息日/节假日区分倍数。"""

    class Kind(models.TextChoices):
        WEEKDAY = 'weekday', '工作日'
        WEEKEND = 'weekend', '休息日'
        HOLIDAY = 'holiday', '法定节假日'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        APPROVED = 'approved', '已批准'
        REJECTED = 'rejected', '已驳回'
        CANCELLED = 'cancelled', '已取消'

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='overtime_requests', verbose_name='员工',
    )
    date = models.DateField(verbose_name='加班日期')
    start_time = models.TimeField(verbose_name='开始时间')
    end_time = models.TimeField(verbose_name='结束时间')
    hours = models.DecimalField(max_digits=4, decimal_places=1, default=0, verbose_name='加班小时')
    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.WEEKDAY, verbose_name='加班类型',
    )
    reason = models.CharField(max_length=300, blank=True, default='', verbose_name='事由')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='overtime_requests_approved', verbose_name='审批人',
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '加班申请'
        verbose_name_plural = '加班申请'
        ordering = ['-date', '-id']
        indexes = [models.Index(fields=['employee', 'date'])]

    def __str__(self):
        return f'{self.employee_id}@{self.date} {self.hours}h'


class AttendanceMonthlySummary(models.Model):
    """月度考勤汇总：供薪资联动（加班费/缺勤扣款）与报表。"""

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='attendance_summaries', verbose_name='员工',
    )
    period = models.CharField(max_length=6, verbose_name='期间(YYYYMM)')
    work_days = models.DecimalField(
        max_digits=5, decimal_places=1, default=0, verbose_name='应出勤天数',
    )
    actual_days = models.DecimalField(
        max_digits=5, decimal_places=1, default=0, verbose_name='实际出勤天数',
    )
    late_count = models.PositiveSmallIntegerField(default=0, verbose_name='迟到次数')
    late_minutes = models.PositiveIntegerField(default=0, verbose_name='迟到分钟')
    early_count = models.PositiveSmallIntegerField(default=0, verbose_name='早退次数')
    early_minutes = models.PositiveIntegerField(default=0, verbose_name='早退分钟')
    absent_days = models.DecimalField(
        max_digits=5, decimal_places=1, default=0, verbose_name='缺勤天数',
    )
    leave_days = models.DecimalField(
        max_digits=5, decimal_places=1, default=0, verbose_name='请假天数',
    )
    missing_count = models.PositiveSmallIntegerField(default=0, verbose_name='缺卡次数')
    overtime_hours = models.DecimalField(
        max_digits=6, decimal_places=1, default=0, verbose_name='加班小时',
    )
    weekday_overtime_hours = models.DecimalField(
        max_digits=6, decimal_places=1, default=0, verbose_name='工作日加班小时',
    )
    weekend_overtime_hours = models.DecimalField(
        max_digits=6, decimal_places=1, default=0, verbose_name='休息日加班小时',
    )
    holiday_overtime_hours = models.DecimalField(
        max_digits=6, decimal_places=1, default=0, verbose_name='节假日加班小时',
    )
    generated_at = models.DateTimeField(auto_now=True, verbose_name='生成时间')

    class Meta:
        verbose_name = '月度考勤汇总'
        verbose_name_plural = '月度考勤汇总'
        ordering = ['-period', 'employee_id']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'period'], name='uniq_attendance_summary_employee_period'),
        ]

    def __str__(self):
        return f'{self.employee_id}@{self.period}'


# ---------------------------------------------------------------------------
# 个人所得税（累计预扣 + 七项专项附加扣除）
# ---------------------------------------------------------------------------


class EmployeeTaxProfile(models.Model):
    """员工个税档案：起征点与专项附加扣除月额（大病医疗年度汇算，按月 0）。"""

    employee = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='tax_profile', verbose_name='员工',
    )
    tax_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('5000.00'), verbose_name='月度起征点',
    )
    children_education = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='子女教育',
    )
    continuing_education = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='继续教育',
    )
    serious_illness = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='大病医疗（年度汇算）',
    )
    housing_loan_interest = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='住房贷款利息',
    )
    housing_rent = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='住房租金',
    )
    elderly_care = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='赡养老人',
    )
    infant_care = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='3岁以下婴幼儿照护',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '个税档案'
        verbose_name_plural = '个税档案'
        ordering = ['employee_id']

    def __str__(self):
        return f'{self.employee_id} 专项扣除 {self.monthly_special_deduction}'

    @property
    def monthly_special_deduction(self):
        fields = (
            'children_education', 'continuing_education', 'serious_illness',
            'housing_loan_interest', 'housing_rent', 'elderly_care', 'infant_care',
        )
        return sum((Decimal(getattr(self, field) or 0) for field in fields), Decimal('0.00'))
