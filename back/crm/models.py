"""CRM 客户关系（M4-6，对标 Compiere C_Lead / CRM_Opportunity / CRM_Contract）。

链路：线索（Lead）→ 资格确认（LeadQualification）→ 转商机（Opportunity）
→ 销售阶段推进（SalesStage）→ 报价（sales.Quotation）→ 合同（CRMContract）。
营销战役/渠道复用 `sales.Campaign`/`sales.Channel`，客户主数据复用 `partners`。
"""
from django.conf import settings
from django.db import models

from roles.data_scope import scoped_manager


class SalesStage(models.Model):
    """销售阶段（对标 CRM_SalesStage）：概率/赢单/输单标记。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='阶段编码')
    name = models.CharField(max_length=100, verbose_name='阶段名称')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    probability = models.PositiveSmallIntegerField(default=0, verbose_name='成交概率(%)')
    is_won = models.BooleanField(default=False, verbose_name='赢单阶段')
    is_lost = models.BooleanField(default=False, verbose_name='输单阶段')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')

    class Meta:
        verbose_name = '销售阶段'
        verbose_name_plural = '销售阶段'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.code} {self.name}'


class LeadSource(models.Model):
    """线索来源（对标 CRM_LeadSource），可关联销售渠道。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='来源编码')
    name = models.CharField(max_length=100, verbose_name='来源名称')
    channel = models.ForeignKey(
        'sales.Channel', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='lead_sources', verbose_name='销售渠道',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')

    class Meta:
        verbose_name = '线索来源'
        verbose_name_plural = '线索来源'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class Lead(models.Model):
    """线索（对标 C_Lead）：联系人/来源/评分，资格确认后可转商机与客户。"""

    class Status(models.TextChoices):
        NEW = 'new', '新线索'
        CONTACTED = 'contacted', '已联系'
        QUALIFIED = 'qualified', '已确认'
        CONVERTED = 'converted', '已转商机'
        LOST = 'lost', '已流失'

    class Rating(models.TextChoices):
        HOT = 'hot', '热'
        WARM = 'warm', '温'
        COLD = 'cold', '冷'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='线索编号')
    name = models.CharField(max_length=150, verbose_name='线索名称/公司')
    contact_person = models.CharField(max_length=50, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=30, blank=True, default='', verbose_name='联系电话')
    email = models.CharField(max_length=120, blank=True, default='', verbose_name='邮箱')
    source = models.ForeignKey(
        LeadSource, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leads', verbose_name='线索来源',
    )
    campaign = models.ForeignKey(
        'sales.Campaign', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leads', verbose_name='营销战役',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leads', verbose_name='已关联客户',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEW, verbose_name='状态',
    )
    rating = models.CharField(
        max_length=10, choices=Rating.choices, default=Rating.WARM, verbose_name='评级',
    )
    estimated_value = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='预估金额',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_leads', verbose_name='负责人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_leads', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_leads', verbose_name='所属部门',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_leads_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '线索'
        verbose_name_plural = '线索'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status']), models.Index(fields=['rating'])]

    def __str__(self):
        return f'{self.code}（{self.name}）'


class LeadQualification(models.Model):
    """线索资格确认（对标 C_LeadQualification）：BANT 评分。"""

    lead = models.OneToOneField(
        Lead, on_delete=models.CASCADE, related_name='qualification', verbose_name='线索',
    )
    score = models.PositiveSmallIntegerField(default=0, verbose_name='评分')
    budget = models.BooleanField(default=False, verbose_name='有预算')
    authority = models.BooleanField(default=False, verbose_name='有决策权')
    need = models.BooleanField(default=False, verbose_name='有需求')
    timing = models.BooleanField(default=False, verbose_name='有时间表')
    qualified = models.BooleanField(default=False, verbose_name='资格通过')
    notes = models.CharField(max_length=500, blank=True, default='', verbose_name='评估说明')
    qualified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='lead_qualifications', verbose_name='评估人',
    )
    qualified_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '线索资格'
        verbose_name_plural = '线索资格'

    def __str__(self):
        return f'{self.lead.code} score={self.score}'


class Opportunity(models.Model):
    """商机（对标 CRM_Opportunity）：阶段推进、报价与合同挂接。"""

    class Status(models.TextChoices):
        OPEN = 'open', '进行中'
        WON = 'won', '赢单'
        LOST = 'lost', '输单'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='商机编号')
    name = models.CharField(max_length=150, verbose_name='商机名称')
    lead = models.ForeignKey(
        Lead, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='opportunities', verbose_name='来源线索',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='crm_opportunities', verbose_name='客户',
    )
    stage = models.ForeignKey(
        SalesStage, on_delete=models.PROTECT,
        related_name='opportunities', verbose_name='销售阶段',
    )
    campaign = models.ForeignKey(
        'sales.Campaign', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='opportunities', verbose_name='营销战役',
    )
    channel = models.ForeignKey(
        'sales.Channel', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities', verbose_name='渠道',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='预计金额')
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.PROTECT,
        related_name='crm_opportunities', verbose_name='币种',
    )
    expected_close_date = models.DateField(null=True, blank=True, verbose_name='预计成交日期')
    probability = models.PositiveSmallIntegerField(default=0, verbose_name='成交概率(%)')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    quotation = models.ForeignKey(
        'sales.Quotation', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities', verbose_name='关联报价单',
    )
    closed_at = models.DateField(null=True, blank=True, verbose_name='关闭日期')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities', verbose_name='负责人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities', verbose_name='所属部门',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_opportunities_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '商机'
        verbose_name_plural = '商机'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status']), models.Index(fields=['stage'])]

    def __str__(self):
        return f'{self.code}（{self.name}）'


class CRMActivity(models.Model):
    """跟进活动（对标 CRM_Activity）：电话/拜访/邮件/任务/备注。"""

    class Type(models.TextChoices):
        CALL = 'call', '电话'
        MEETING = 'meeting', '拜访/会议'
        EMAIL = 'email', '邮件'
        TASK = 'task', '任务'
        NOTE = 'note', '备注'

    class Status(models.TextChoices):
        PLANNED = 'planned', '计划中'
        DONE = 'done', '已完成'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    activity_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.CALL, verbose_name='活动类型',
    )
    subject = models.CharField(max_length=150, verbose_name='主题')
    description = models.TextField(blank=True, default='', verbose_name='内容')
    lead = models.ForeignKey(
        Lead, null=True, blank=True, on_delete=models.CASCADE,
        related_name='activities', verbose_name='线索',
    )
    opportunity = models.ForeignKey(
        Opportunity, null=True, blank=True, on_delete=models.CASCADE,
        related_name='activities', verbose_name='商机',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_activities', verbose_name='客户',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_activities', verbose_name='执行人',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PLANNED, verbose_name='状态',
    )
    scheduled_at = models.DateTimeField(null=True, blank=True, verbose_name='计划时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    outcome = models.CharField(max_length=300, blank=True, default='', verbose_name='结果')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_activities', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_activities', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_activities_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '跟进活动'
        verbose_name_plural = '跟进活动'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_activity_type_display()} {self.subject}'


class CRMContract(models.Model):
    """CRM 合同（对标 CRM_Contract）：商机/报价转合同。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '生效'
        CLOSED = 'closed', '已结束'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='合同编号')
    name = models.CharField(max_length=150, verbose_name='合同名称')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='crm_contracts', verbose_name='客户',
    )
    opportunity = models.ForeignKey(
        Opportunity, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='contracts', verbose_name='商机',
    )
    quotation = models.ForeignKey(
        'sales.Quotation', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_contracts', verbose_name='报价单',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='合同金额')
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.PROTECT,
        related_name='crm_contracts', verbose_name='币种',
    )
    start_date = models.DateField(null=True, blank=True, verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    signed_at = models.DateField(null=True, blank=True, verbose_name='签署日期')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_contracts', verbose_name='负责人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_contracts', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_contracts', verbose_name='所属部门',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='crm_contracts_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'CRM 合同'
        verbose_name_plural = 'CRM 合同'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.name}）'
