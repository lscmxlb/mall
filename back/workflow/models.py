from django.conf import settings
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from django.core.exceptions import ValidationError

from roles.data_scope import scoped_manager

class ApprovalFlow(models.Model):
    """审批流程定义"""
    name = models.CharField(max_length=100, verbose_name='流程名称')
    description = models.TextField(blank=True, verbose_name='描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='approval_flows_created',
        verbose_name='创建人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '审批流程'
        verbose_name_plural = '审批流程'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name
    
    def get_absolute_url(self):
        return reverse('workflow:flow_detail', kwargs={'pk': self.pk})

class ApprovalNode(models.Model):
    """审批节点"""
    FLOW_NODE_TYPES = [
        ('user', '指定用户'),
        ('role', '角色'),
        ('auto', '自动通过'),
        ('conditional', '条件判断'),
    ]
    
    flow = models.ForeignKey(
        ApprovalFlow, 
        on_delete=models.CASCADE,
        related_name='nodes',
        verbose_name='所属流程'
    )
    name = models.CharField(max_length=100, verbose_name='节点名称')
    order = models.PositiveIntegerField(verbose_name='顺序')
    node_type = models.CharField(
        max_length=20, 
        choices=FLOW_NODE_TYPES,
        default='user',
        verbose_name='节点类型'
    )
    # 对于不同类型的节点，使用不同的字段
    user_id = models.PositiveIntegerField(null=True, blank=True, verbose_name='指定用户ID')
    role_id = models.PositiveIntegerField(null=True, blank=True, verbose_name='角色ID')
    condition_rules = models.JSONField(
        null=True, 
        blank=True, 
        verbose_name='条件规则（JSON格式）'
    )
    required = models.BooleanField(default=True, verbose_name='是否必需')
    timeout_days = models.PositiveIntegerField(
        default=7, 
        verbose_name='超时天数'
    )
    comments_required = models.BooleanField(
        default=False, 
        verbose_name='是否需要评论'
    )
    
    class Meta:
        verbose_name = '审批节点'
        verbose_name_plural = '审批节点'
        ordering = ['flow', 'order']
    
    def __str__(self):
        return f'{self.flow.name} - {self.name}'
    
    def clean(self):
        if self.node_type == 'user' and not self.user_id:
            raise ValidationError('指定用户节点必须设置用户ID')
        if self.node_type == 'role' and not self.role_id:
            raise ValidationError('角色节点必须设置角色ID')

class ApprovalRecord(models.Model):
    """审批记录"""
    STATUS_CHOICES = [
        ('pending', '待审批'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('cancelled', '已取消'),
        ('expired', '已过期'),
    ]

    # 数据权限（M0）：按发起人/部门/组织裁剪审批中心列表
    objects = scoped_manager('created_by', 'department', 'org')
    
    flow = models.ForeignKey(
        ApprovalFlow, 
        on_delete=models.PROTECT,
        verbose_name='审批流程'
    )
    content_type = models.ForeignKey(
        ContentType, 
        on_delete=models.PROTECT,
        verbose_name='内容类型'
    )
    object_id = models.PositiveIntegerField(verbose_name='对象ID')
    content_object = GenericForeignKey('content_type', 'object_id')

    doc_type = models.CharField(
        max_length=50, blank=True, default='', verbose_name='单据类型'
    )
    context = models.JSONField(
        null=True, blank=True, verbose_name='提交上下文快照',
        help_text='发起审批时的业务上下文（如金额/供应商），用于条件节点判定与流转重放',
    )
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='pending',
        verbose_name='状态'
    )
    current_node = models.ForeignKey(
        ApprovalNode, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='当前节点'
    )
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='approvals_initiated',
        verbose_name='发起人'
    )
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approval_records', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approval_records', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='通过时间')
    rejected_at = models.DateTimeField(null=True, blank=True, verbose_name='驳回时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    expired_at = models.DateTimeField(null=True, blank=True, verbose_name='过期时间')
    
    class Meta:
        verbose_name = '审批记录'
        verbose_name_plural = '审批记录'
        unique_together = ['content_type', 'object_id']
    
    def __str__(self):
        return f'{self.content_object} - {self.get_status_display()}'

class ApprovalLog(models.Model):
    """审批日志"""
    ACTION_CHOICES = [
        ('approve', '通过'),
        ('reject', '驳回'),
        ('comment', '评论'),
        ('assign', '分配'),
        ('reassign', '重新分配'),
        ('timeout', '超时'),
        ('cancel', '取消'),
    ]
    
    record = models.ForeignKey(
        ApprovalRecord, 
        on_delete=models.CASCADE,
        related_name='logs',
        verbose_name='审批记录'
    )
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='approval_logs',
        verbose_name='操作人'
    )
    action = models.CharField(
        max_length=20, 
        choices=ACTION_CHOICES,
        verbose_name='操作'
    )
    comment = models.TextField(blank=True, verbose_name='意见')
    changes = models.JSONField(
        null=True, 
        blank=True, 
        verbose_name='变更内容'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')
    
    class Meta:
        verbose_name = '审批日志'
        verbose_name_plural = '审批日志'
        ordering = ['-created_at']
    
    def __str__(self):
        return f'{self.record} - {self.get_action_display()}'

class ApprovalAssignment(models.Model):
    """审批任务分配"""
    record = models.ForeignKey(
        ApprovalRecord, 
        on_delete=models.CASCADE,
        related_name='assignments',
        verbose_name='审批记录'
    )
    node = models.ForeignKey(
        ApprovalNode, 
        on_delete=models.CASCADE,
        verbose_name='节点'
    )
    assigned_to = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        verbose_name='分配给'
    )
    assigned_at = models.DateTimeField(auto_now_add=True, verbose_name='分配时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '待处理'),
            ('completed', '已完成'),
            ('rejected', '已拒绝'),
        ],
        default='pending',
        verbose_name='状态'
    )
    
    class Meta:
        verbose_name = '审批任务分配'
        verbose_name_plural = '审批任务分配'
    
    def __str__(self):
        return f'{self.record} - {self.assigned_to.username}'


class ApprovalPolicy(models.Model):
    """审批策略（D19）：单据类型 + 命中条件 → 审批流。

    未命中任何启用策略 = 免审直通（出厂默认，采购单等业务单据不自带硬编码审批）。
    条件为空即全部命中；多条命中按 priority 升序取首条。
    """
    DOC_TYPE_CHOICES = [
        ('purchase_order', '采购单'),
        ('production_order', '生产单'),
        ('requisition', '采购申请'),
        ('quotation', '报价单'),
        ('sales_order', '销售订单'),
    ]

    name = models.CharField(max_length=100, verbose_name='策略名称')
    doc_type = models.CharField(
        max_length=50, choices=DOC_TYPE_CHOICES, verbose_name='单据类型'
    )
    condition = models.JSONField(
        null=True, blank=True, verbose_name='命中条件',
        help_text='空=全部命中；支持金额 amount_gte/gt/lte/lt、数量 quantity_gte/gt/lte/lt、'
                  '折扣率 discount_gte/gt/lte/lt、partner_id、sku_id，多键为与逻辑',
    )
    flow = models.ForeignKey(
        ApprovalFlow, on_delete=models.PROTECT,
        related_name='policies', verbose_name='审批流'
    )
    priority = models.PositiveIntegerField(
        default=100, verbose_name='优先级', help_text='数值小者优先，首条命中生效'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='approval_policies_created',
        verbose_name='创建人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '审批策略'
        verbose_name_plural = '审批策略'
        ordering = ['doc_type', 'priority', 'id']

    def __str__(self):
        return f'{self.get_doc_type_display()} - {self.name}'