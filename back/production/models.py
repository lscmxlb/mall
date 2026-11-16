from django.conf import settings
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import ShadowDocStatusMixin
from roles.data_scope import scoped_manager


class Bom(models.Model):
    """物料清单（D24）：目标 SKU × 版本 × 状态。

    多层 BOM：BomItem 子件本身可以再挂 BOM（半成品），展开时逐层递归；
    同一 SKU 同时最多一个启用（active）版本，激活新版本时旧版本自动归档。
    单号统一经 D20 取号（biz_type=bom，服务层生成）；版本号按 SKU 内自增。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '启用'
        ARCHIVED = 'archived', '已归档'

    code = models.CharField(max_length=50, unique=True, verbose_name='BOM 编号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='boms', verbose_name='目标 SKU',
    )
    version = models.PositiveIntegerField(verbose_name='版本号')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    remark = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='boms_created', verbose_name='创建人',
    )
    activated_at = models.DateTimeField(null=True, blank=True, verbose_name='启用时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '物料清单'
        verbose_name_plural = '物料清单'
        ordering = ['-created_at']
        unique_together = [['sku', 'version']]

    def __str__(self):
        return f'{self.code}（{self.sku.code} v{self.version}）'


class BomItem(models.Model):
    """BOM 子件：单位用量（产出 1 个目标 SKU 所需数量）+ 损耗率（百分数）。"""

    bom = models.ForeignKey(
        Bom, on_delete=models.CASCADE,
        related_name='items', verbose_name='物料清单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='bom_items', verbose_name='子件 SKU',
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=4, verbose_name='单位用量')
    loss_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='损耗率(%)',
        help_text='需求量 = 上层数量 × 单位用量 × (1 + 损耗率/100)',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'BOM 子件'
        verbose_name_plural = 'BOM 子件'
        ordering = ['id']
        unique_together = [['bom', 'sku']]

    def __str__(self):
        return f'{self.bom.code} - {self.sku.code} x {self.quantity}'

    @property
    def effective_quantity(self):
        """含损耗的单耗：quantity × (1 + loss_rate/100)。"""
        return self.quantity * (1 + self.loss_rate / 100)


class ProductionOrder(ShadowDocStatusMixin, models.Model):
    """生产单（D24）：单层领料 + 半成品自动子单（多层经子单分层卷积）。

    状态机：draft → confirmed →（分批领料/产出）in_progress → completed；
    draft/confirmed 且未领料未产出可 cancelled。
    确认时按 BOM 快照生成领料行；半成品子件自动生成子单（draft，父单领用半成品，
    子单完工 produce_in 入库后供料）。领料 produce_issue（材料出库）、产出 produce_in
    （成品入库）均经 warehouse.services.record_movement；废品登记不计入完工数量；
    produced_quantity 达标（>= quantity）自动结单。单号经 D20（biz_type=production_order）。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        IN_PROGRESS = 'in_progress', '生产中'
        COMPLETED = 'completed', '已完工'
        CANCELLED = 'cancelled', '已取消'

    # doc_status 影子映射（D26）：旧 status 仍是唯一事实源
    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.CONFIRMED: DocStatus.IN_PROGRESS,
        Status.IN_PROGRESS: DocStatus.IN_PROGRESS,
        Status.COMPLETED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='生产单号')
    bom = models.ForeignKey(
        Bom, on_delete=models.PROTECT,
        related_name='production_orders', verbose_name='BOM',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='production_orders', verbose_name='产出 SKU',
    )
    quantity = models.PositiveIntegerField(verbose_name='计划产量')
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='production_orders', verbose_name='领料/产出仓库',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    parent_order = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='sub_orders', verbose_name='父生产单（半成品自动子单）',
    )
    order_date = models.DateField(verbose_name='投产日期')
    expected_date = models.DateField(null=True, blank=True, verbose_name='预计完工日期')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    produced_quantity = models.PositiveIntegerField(default=0, verbose_name='累计产出数量')
    waste_quantity = models.PositiveIntegerField(default=0, verbose_name='累计废品数量')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='production_orders_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='production_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='production_orders', verbose_name='所属部门',
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开工时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完工时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '生产单'
        verbose_name_plural = '生产单'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.sku.code} x {self.quantity}，{self.get_status_display()}）'

    @property
    def remaining_quantity(self):
        return self.quantity - self.produced_quantity

    @property
    def is_sub_order(self):
        return self.parent_order_id is not None


class ProductionOrderLine(models.Model):
    """生产单领料行：确认时按 BOM 快照生成的直接子件需求（领料上限）。"""

    order = models.ForeignKey(
        ProductionOrder, on_delete=models.CASCADE,
        related_name='lines', verbose_name='生产单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='production_order_lines', verbose_name='物料 SKU',
    )
    required_quantity = models.PositiveIntegerField(verbose_name='应领数量', help_text='基本单位数量（库存/过账口径）')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='production_order_lines', verbose_name='计量单位',
    )
    qty_entered = models.DecimalField(max_digits=12, decimal_places=4, default=0, verbose_name='录入数量')
    qty_converted = models.DecimalField(max_digits=12, decimal_places=4, default=0, verbose_name='折算后数量')
    issued_quantity = models.PositiveIntegerField(default=0, verbose_name='累计已领数量')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '生产单领料行'
        verbose_name_plural = '生产单领料行'
        ordering = ['id']
        unique_together = [['order', 'sku']]

    def __str__(self):
        return f'{self.order.code} - {self.sku.code} x {self.required_quantity}'

    @property
    def outstanding_quantity(self):
        return self.required_quantity - self.issued_quantity


class ProductionOrderCost(models.Model):
    """生产费用行（D24）：人工/制造费用等工费录入，完工时按合格产出分摊。"""

    class CostType(models.TextChoices):
        LABOR = 'labor', '人工费用'
        MANUFACTURING = 'manufacturing', '制造费用'
        OTHER = 'other', '其他费用'

    order = models.ForeignKey(
        ProductionOrder, on_delete=models.CASCADE,
        related_name='cost_lines', verbose_name='生产单',
    )
    cost_type = models.CharField(
        max_length=20, choices=CostType.choices, default=CostType.LABOR, verbose_name='费用类型',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    remark = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='production_costs_created', verbose_name='录入人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '生产费用行'
        verbose_name_plural = '生产费用行'
        ordering = ['id']

    def __str__(self):
        return f'{self.order.code} - {self.get_cost_type_display()} ¥{self.amount}'


class Demand(models.Model):
    """独立需求（对标 M_Demand，M4-1）：与销售预测互补的「非订单驱动」需求。

    需求单按需求日期汇总 SKU 需求数量，状态 draft→active→closed/cancelled；
    仅 active 需求参与 MRP 毛需求汇总（源单据可再拆到 DemandLine.required_date）。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '生效'
        CLOSED = 'closed', '已关闭'
        CANCELLED = 'cancelled', '已取消'

    code = models.CharField(max_length=50, unique=True, verbose_name='需求单号')
    demand_date = models.DateField(verbose_name='需求日期')
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT, null=True, blank=True,
        related_name='demands', verbose_name='需求仓库',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='demands_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='demands', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='demands', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '独立需求'
        verbose_name_plural = '独立需求'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.demand_date}，{self.get_status_display()}）'


class DemandLine(models.Model):
    """独立需求行：SKU × 数量 × 需求日期（基本单位整数数量）。"""

    demand = models.ForeignKey(
        Demand, on_delete=models.CASCADE, related_name='lines', verbose_name='需求单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT, related_name='demand_lines', verbose_name='SKU',
    )
    quantity = models.PositiveIntegerField(verbose_name='需求数量')
    required_date = models.DateField(verbose_name='需求日期')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')

    class Meta:
        verbose_name = '独立需求行'
        verbose_name_plural = '独立需求行'
        ordering = ['required_date', 'id']
        unique_together = [['demand', 'sku']]

    def __str__(self):
        return f'{self.demand.code} - {self.sku.code} x {self.quantity}'


class Forecast(models.Model):
    """销售预测（对标 M_Forecast，M4-1）：按期间汇总 SKU 预测数量。

    状态 draft→active→closed；仅 active 预测参与 MRP 毛需求汇总。
    同期间内同一 SKU 仅允许一行（ForecastLine 唯一约束）。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '生效'
        CLOSED = 'closed', '已关闭'

    code = models.CharField(max_length=50, unique=True, verbose_name='预测单号')
    period_start = models.DateField(verbose_name='预测开始日期')
    period_end = models.DateField(verbose_name='预测结束日期')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='forecasts_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='forecasts', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='forecasts', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '销售预测'
        verbose_name_plural = '销售预测'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.period_start}~{self.period_end}，{self.get_status_display()}）'


class ForecastLine(models.Model):
    """预测行：SKU × 预测数量。"""

    forecast = models.ForeignKey(
        Forecast, on_delete=models.CASCADE, related_name='lines', verbose_name='预测单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT, related_name='forecast_lines', verbose_name='SKU',
    )
    quantity = models.PositiveIntegerField(verbose_name='预测数量')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')

    class Meta:
        verbose_name = '预测行'
        verbose_name_plural = '预测行'
        ordering = ['id']
        unique_together = [['forecast', 'sku']]

    def __str__(self):
        return f'{self.forecast.code} - {self.sku.code} x {self.quantity}'


class Resource(models.Model):
    """产能资源（对标 S_Resource，M4-1）：设备/班组等，按日产能（小时）排程。"""

    class ResourceType(models.TextChoices):
        MACHINE = 'machine', '设备'
        LABOR = 'labor', '人力'
        OTHER = 'other', '其他'

    code = models.CharField(max_length=50, unique=True, verbose_name='资源编码')
    name = models.CharField(max_length=100, verbose_name='资源名称')
    resource_type = models.CharField(
        max_length=20, choices=ResourceType.choices, default=ResourceType.MACHINE, verbose_name='资源类型',
    )
    daily_capacity = models.DecimalField(
        max_digits=12, decimal_places=2, default=8, verbose_name='日产能（小时）',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='resources', verbose_name='所属仓库',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '产能资源'
        verbose_name_plural = '产能资源'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class ResourceAssignment(models.Model):
    """资源占用（对标 S_ResourceAssignment，M4-1）：生产单 × 资源 × 起止日期 × 日投入工时。

    冲突检测按日累计：同一资源同一天所有占用的小时数不得超过日产能。
    """

    resource = models.ForeignKey(
        Resource, on_delete=models.CASCADE, related_name='assignments', verbose_name='资源',
    )
    order = models.ForeignKey(
        ProductionOrder, on_delete=models.CASCADE, related_name='assignments', verbose_name='生产单',
    )
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(verbose_name='结束日期')
    hours_per_day = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='日投入工时')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='resource_assignments_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '资源占用'
        verbose_name_plural = '资源占用'
        ordering = ['start_date', 'id']

    def __str__(self):
        return f'{self.resource.code}@{self.start_date}~{self.end_date}'


class ProductionOrderLog(models.Model):
    """生产单操作日志：状态流转、领料与产出留痕。"""

    order = models.ForeignKey(
        ProductionOrder, on_delete=models.CASCADE,
        related_name='logs', verbose_name='生产单',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='production_order_logs', verbose_name='操作人',
    )
    action = models.CharField(max_length=50, verbose_name='操作')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')

    class Meta:
        verbose_name = '生产单日志'
        verbose_name_plural = '生产单日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.code} - {self.action}'
