"""项目 + 工时费用（M4-2，对标 Compiere C_Project / S_TimeExpense）。

- 项目树：Project → ProjectPhase → ProjectTask，ProjectLine 记预算/收入/成本计划；
- 项目领料 ProjectIssue（DocumentModel，doc_type=project_issue）：
  完成时经 warehouse.record_movement 出库，按成本引擎回填行成本，
  归集项目材料成本，并过账 借 合同履约成本 / 贷 库存商品；
- 工时费用 TimeExpense（DocumentModel，doc_type=time_expense）：
  行挂 ExpenseType（工时/费用类型与默认费率），完成时按工时×费率或行金额汇总，
  生成员工应付（partners.BusinessPartner type=employee）并过账
  借 合同履约成本 / 贷 应付账款。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from common_doc.models import DocumentModel
from roles.data_scope import scoped_manager

MONEY = Decimal('0.01')
QTY = Decimal('0.0001')


class Project(models.Model):
    """项目（对标 C_Project）：客户合同/内部项目，含阶段/任务/计划行与成本归集。"""

    class Type(models.TextChoices):
        TIME_MATERIAL = 'time_material', '计时材料'
        FIXED_PRICE = 'fixed_price', '固定总价'
        INTERNAL = 'internal', '内部项目'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '进行中'
        COMPLETED = 'completed', '已完成'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='项目编号')
    name = models.CharField(max_length=150, verbose_name='项目名称')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.PROTECT,
        related_name='projects', verbose_name='客户',
    )
    project_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.TIME_MATERIAL, verbose_name='项目类型',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='projects_managed', verbose_name='项目经理',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='projects', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='projects', verbose_name='所属部门',
    )
    start_date = models.DateField(null=True, blank=True, verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    contract_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='合同金额',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.PROTECT,
        related_name='projects', verbose_name='币种',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='projects_created', verbose_name='创建人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '项目'
        verbose_name_plural = '项目'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status'])]

    def __str__(self):
        return f'{self.code}（{self.name}）'

    def material_cost(self):
        from django.db.models import Sum

        return self.issues.filter(doc_status='CO').aggregate(
            total=Sum('total_cost'),
        )['total'] or Decimal('0.00')

    def labor_cost(self):
        from django.db.models import Sum

        return self.time_expenses.filter(doc_status='CO').aggregate(
            total=Sum('total_amount'),
        )['total'] or Decimal('0.00')

    def total_cost(self):
        return (self.material_cost() + self.labor_cost()).quantize(MONEY)

    def margin(self):
        return (Decimal(self.contract_amount or 0) - self.total_cost()).quantize(MONEY)


class ProjectPhase(models.Model):
    """项目阶段（对标 C_ProjectPhase）：项目树第二层。"""

    class Status(models.TextChoices):
        OPEN = 'open', '进行中'
        CLOSED = 'closed', '已关闭'

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name='phases', verbose_name='项目',
    )
    name = models.CharField(max_length=100, verbose_name='阶段名称')
    sequence = models.PositiveSmallIntegerField(default=10, verbose_name='排序')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    planned_start = models.DateField(null=True, blank=True, verbose_name='计划开始')
    planned_end = models.DateField(null=True, blank=True, verbose_name='计划结束')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '项目阶段'
        verbose_name_plural = '项目阶段'
        ordering = ['sequence', 'id']
        unique_together = [['project', 'name']]

    def __str__(self):
        return f'{self.project.code} - {self.name}'


class ProjectTask(models.Model):
    """项目任务（对标 C_ProjectTask）：阶段下的可执行任务。"""

    class Status(models.TextChoices):
        OPEN = 'open', '待开始'
        IN_PROGRESS = 'in_progress', '进行中'
        DONE = 'done', '已完成'

    phase = models.ForeignKey(
        ProjectPhase, on_delete=models.CASCADE, related_name='tasks', verbose_name='阶段',
    )
    name = models.CharField(max_length=100, verbose_name='任务名称')
    sequence = models.PositiveSmallIntegerField(default=10, verbose_name='排序')
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='project_tasks', verbose_name='负责人',
    )
    planned_hours = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='计划工时',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '项目任务'
        verbose_name_plural = '项目任务'
        ordering = ['sequence', 'id']
        unique_together = [['phase', 'name']]

    def __str__(self):
        return f'{self.phase.project.code} - {self.name}'

    @property
    def project(self):
        return self.phase.project


class ProjectLine(models.Model):
    """项目计划行（对标 C_ProjectLine）：预算/收入/成本计划，与实际归集对比。"""

    class Type(models.TextChoices):
        BUDGET = 'budget', '预算'
        REVENUE = 'revenue', '收入计划'
        COST = 'cost', '成本计划'

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name='lines', verbose_name='项目',
    )
    phase = models.ForeignKey(
        ProjectPhase, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='lines', verbose_name='阶段',
    )
    task = models.ForeignKey(
        ProjectTask, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='lines', verbose_name='任务',
    )
    line_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.BUDGET, verbose_name='行类型',
    )
    name = models.CharField(max_length=150, verbose_name='名称')
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='数量',
    )
    planned_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='计划金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '项目计划行'
        verbose_name_plural = '项目计划行'
        ordering = ['id']

    def __str__(self):
        return f'{self.project.code} - {self.name}'


class ProjectIssue(DocumentModel):
    """项目领料（对标 C_ProjectIssue）：完成时出库并归集项目材料成本。"""

    doc_type = 'project_issue'
    approval_doc_type = 'project_issue'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='领料单号')
    project = models.ForeignKey(
        Project, on_delete=models.PROTECT, related_name='issues', verbose_name='项目',
    )
    phase = models.ForeignKey(
        ProjectPhase, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='issues', verbose_name='阶段',
    )
    task = models.ForeignKey(
        ProjectTask, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='issues', verbose_name='任务',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='project_issues', verbose_name='领料仓库',
    )
    doc_date = models.DateField(verbose_name='领料日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    total_cost = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='材料成本',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='project_issues', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='project_issues', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='project_issues_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '项目领料'
        verbose_name_plural = '项目领料'
        ordering = ['-doc_date', '-id']
        indexes = [models.Index(fields=['doc_status'])]

    def __str__(self):
        return f'{self.doc_no}（{self.project.code}）'

    def approval_context(self):
        return {'amount': str(self.total_cost), 'project_id': self.project_id}

    def before_complete(self, operator=None, **ctx):
        from .services import validate_project_issue

        validate_project_issue(self)

    def after_complete(self, operator=None, **ctx):
        from .services import apply_project_issue

        apply_project_issue(self, operator=operator)
        self.refresh_from_db()

    def after_reverse(self, operator=None, **ctx):
        from .services import reverse_project_issue

        reverse_project_issue(self, operator=operator, reason='冲销')
        self.refresh_from_db()


class ProjectIssueLine(models.Model):
    """项目领料行：SKU × 数量，出库后回填单位成本与金额。"""

    issue = models.ForeignKey(
        ProjectIssue, on_delete=models.CASCADE, related_name='lines', verbose_name='领料单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='project_issue_lines', verbose_name='SKU',
    )
    quantity = models.PositiveIntegerField(verbose_name='数量')
    locator = models.ForeignKey(
        'warehouse.Locator', null=True, blank=True, on_delete=models.PROTECT,
        related_name='project_issue_lines', verbose_name='库位',
    )
    lot = models.ForeignKey(
        'warehouse.Lot', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='project_issue_lines', verbose_name='批次',
    )
    serial_no = models.CharField(max_length=1000, blank=True, default='', verbose_name='序列号')
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='单位成本',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='金额',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')

    class Meta:
        verbose_name = '项目领料行'
        verbose_name_plural = '项目领料行'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.sku.code} x{self.quantity}'


class ExpenseType(models.Model):
    """费用/工时类型（对标 S_ExpenseType / S_TimeType）：默认费率与计量单位。"""

    class Unit(models.TextChoices):
        HOUR = 'hour', '小时'
        DAY = 'day', '天'
        PIECE = 'piece', '次'

    code = models.CharField(max_length=30, unique=True, verbose_name='编码')
    name = models.CharField(max_length=100, verbose_name='名称')
    unit = models.CharField(
        max_length=20, choices=Unit.choices, default=Unit.HOUR, verbose_name='计量单位',
    )
    default_rate = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='默认费率',
    )
    is_billable = models.BooleanField(default=True, verbose_name='可计费')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '费用类型'
        verbose_name_plural = '费用类型'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class TimeExpense(DocumentModel):
    """工时费用单（对标 S_TimeExpense）：完成时生成员工应付并归集项目成本。"""

    doc_type = 'time_expense'
    approval_doc_type = 'time_expense'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='工时费用单号')
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='time_expenses', verbose_name='员工',
    )
    project = models.ForeignKey(
        Project, on_delete=models.PROTECT, related_name='time_expenses', verbose_name='项目',
    )
    phase = models.ForeignKey(
        ProjectPhase, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expenses', verbose_name='阶段',
    )
    task = models.ForeignKey(
        ProjectTask, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expenses', verbose_name='任务',
    )
    doc_date = models.DateField(verbose_name='费用日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    total_hours = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name='合计工时',
    )
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='合计金额',
    )
    payable = models.OneToOneField(
        'finance.Payable', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expense', verbose_name='应付单',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expenses', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expenses', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expenses_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '工时费用'
        verbose_name_plural = '工时费用'
        ordering = ['-doc_date', '-id']
        indexes = [models.Index(fields=['doc_status'])]

    def __str__(self):
        return f'{self.doc_no}（{self.project.code}）'

    def approval_context(self):
        return {'amount': str(self.total_amount), 'project_id': self.project_id}

    def before_complete(self, operator=None, **ctx):
        from .services import validate_time_expense

        validate_time_expense(self)

    def after_complete(self, operator=None, **ctx):
        from .services import apply_time_expense

        apply_time_expense(self, operator=operator)
        self.refresh_from_db()

    def after_reverse(self, operator=None, **ctx):
        from .services import reverse_time_expense

        reverse_time_expense(self, operator=operator)
        self.refresh_from_db()


class TimeExpenseLine(models.Model):
    """工时费用行：日期 × 费用类型 × 工时 × 费率（或直接金额）。"""

    time_expense = models.ForeignKey(
        TimeExpense, on_delete=models.CASCADE, related_name='lines', verbose_name='工时费用单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    expense_type = models.ForeignKey(
        ExpenseType, on_delete=models.PROTECT,
        related_name='lines', verbose_name='费用类型',
    )
    task = models.ForeignKey(
        ProjectTask, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='time_expense_lines', verbose_name='任务',
    )
    work_date = models.DateField(verbose_name='工作日期')
    hours = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='工时',
    )
    rate = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='费率',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '工时费用行'
        verbose_name_plural = '工时费用行'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.expense_type.code} {self.hours}'


# ---------------------------------------------------------------------------
# 培训（M4-12，对标 Compiere S_Training / S_Training_Class）
# ---------------------------------------------------------------------------

class Training(models.Model):
    """培训课程。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='课程编码')
    name = models.CharField(max_length=200, verbose_name='课程名称')
    category = models.CharField(max_length=100, blank=True, default='', verbose_name='类别')
    description = models.TextField(blank=True, default='', verbose_name='说明')
    duration_hours = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, verbose_name='课时',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '培训课程'
        verbose_name_plural = '培训课程'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class TrainingClass(models.Model):
    """培训班次：课程 × 时间 × 场地。"""

    class Status(models.TextChoices):
        PLANNED = 'planned', '计划中'
        OPEN = 'open', '报名中'
        CLOSED = 'closed', '已结束'
        CANCELLED = 'cancelled', '已取消'

    training = models.ForeignKey(
        Training, on_delete=models.CASCADE, related_name='classes', verbose_name='课程',
    )
    code = models.CharField(max_length=50, unique=True, verbose_name='班次编码')
    name = models.CharField(max_length=200, verbose_name='班次名称')
    start_date = models.DateField(null=True, blank=True, verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    location = models.CharField(max_length=200, blank=True, default='', verbose_name='地点')
    instructor = models.CharField(max_length=100, blank=True, default='', verbose_name='讲师')
    capacity = models.PositiveIntegerField(default=30, verbose_name='容量')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PLANNED, verbose_name='状态',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '培训班次'
        verbose_name_plural = '培训班次'
        ordering = ['start_date', 'id']

    def __str__(self):
        return f'{self.code} {self.name}'

    @property
    def enrolled_count(self):
        return self.enrollments.exclude(status=TrainingEnrollment.Status.CANCELLED).count()


class TrainingEnrollment(models.Model):
    """培训报名（员工 × 班次）。"""

    class Status(models.TextChoices):
        ENROLLED = 'enrolled', '已报名'
        COMPLETED = 'completed', '已完成'
        CANCELLED = 'cancelled', '已取消'

    training_class = models.ForeignKey(
        TrainingClass, on_delete=models.CASCADE, related_name='enrollments',
        verbose_name='班次',
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='training_enrollments', verbose_name='员工',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ENROLLED, verbose_name='状态',
    )
    score = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, verbose_name='考核成绩',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')

    class Meta:
        verbose_name = '培训报名'
        verbose_name_plural = '培训报名'
        ordering = ['-enrolled_at', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['training_class', 'employee'], name='uniq_training_employee'),
        ]

    def __str__(self):
        return f'{self.training_class_id}:{self.employee_id}'
