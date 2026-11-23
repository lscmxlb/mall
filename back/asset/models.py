"""资产 + 折旧 + 处置（M4-3，对标 Compiere A_Asset / A_AssetGroup）。

- `AssetGroup`/`Asset`：资产卡片与分组（直线法/工作量法参数）；
- `AssetDelivery`：领用交付与归还；`AssetRegistration`：保修/注册信息；
- `DepreciationRun`（DocumentModel，doc_type=asset_depreciation）：
  月度计提单，完成时更新资产累计折旧，过账 借 折旧费用 / 贷 累计折旧；
- `AssetRetirement`（DocumentModel，doc_type=asset_retirement）：
  处置单，完成时结清资产并过账，差额计入资产处置损益（6115）。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F

from common_doc.models import DocumentModel
from roles.data_scope import scoped_manager

MONEY = Decimal('0.01')


class AssetGroup(models.Model):
    """资产分组：折旧方法/年限/残值率的默认来源。"""

    class Method(models.TextChoices):
        STRAIGHT_LINE = 'straight_line', '直线法'
        UNITS = 'units', '工作量法'
        DOUBLE_DECLINING = 'double_declining', '双倍余额递减法'
        SUM_OF_YEARS = 'sum_of_years', '年数总和法'

    code = models.CharField(max_length=50, unique=True, verbose_name='分组编码')
    name = models.CharField(max_length=100, verbose_name='分组名称')
    method = models.CharField(
        max_length=20, choices=Method.choices, default=Method.STRAIGHT_LINE,
        verbose_name='折旧方法',
    )
    useful_life_months = models.PositiveIntegerField(default=60, verbose_name='使用月数')
    salvage_rate = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='残值率',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '资产分组'
        verbose_name_plural = '资产分组'
        ordering = ['code']

    def __str__(self):
        return f'{self.code}（{self.name}）'


class Asset(models.Model):
    """资产卡片（对标 A_Asset）：原值/残值/折旧参数与累计折旧。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        IN_SERVICE = 'in_service', '在用'
        RETIRED = 'retired', '已处置'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='资产编号')
    name = models.CharField(max_length=150, verbose_name='资产名称')
    group = models.ForeignKey(
        AssetGroup, null=True, blank=True, on_delete=models.PROTECT,
        related_name='assets', verbose_name='资产分组',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='assets', verbose_name='关联商品',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    method = models.CharField(
        max_length=20, choices=AssetGroup.Method.choices,
        default=AssetGroup.Method.STRAIGHT_LINE, verbose_name='折旧方法',
    )
    acquisition_date = models.DateField(null=True, blank=True, verbose_name='购置日期')
    in_service_date = models.DateField(null=True, blank=True, verbose_name='启用日期')
    retired_date = models.DateField(null=True, blank=True, verbose_name='处置日期')
    cost = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='原值')
    salvage_value = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='预计残值',
    )
    useful_life_months = models.PositiveIntegerField(default=60, verbose_name='使用月数')
    total_units = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='预计总工作量',
    )
    units_used = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='已使用工作量',
    )
    accumulated_depreciation = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='累计折旧',
    )
    depreciated_months = models.PositiveIntegerField(
        default=0, verbose_name='已计提月数',
        help_text='双倍余额递减/年数总和法按已计提月数确定折旧进度',
    )
    last_depreciation_period = models.CharField(
        max_length=6, blank=True, default='', verbose_name='最后计提期间',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='assets', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='assets', verbose_name='所属部门',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='assets_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '资产'
        verbose_name_plural = '资产'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status'])]

    def __str__(self):
        return f'{self.code}（{self.name}）'

    @property
    def depreciable_base(self):
        return max(Decimal(self.cost or 0) - Decimal(self.salvage_value or 0), Decimal('0'))

    @property
    def monthly_depreciation(self):
        """当前口径的月折旧额：双倍余额递减/年数总和按期初净值与已计提月数计算。"""
        if self.method == AssetGroup.Method.UNITS or not self.useful_life_months:
            return Decimal('0.00')
        if self.method in (
            AssetGroup.Method.DOUBLE_DECLINING, AssetGroup.Method.SUM_OF_YEARS,
        ):
            from .services import _depreciation_amount

            return _depreciation_amount(self)
        return (self.depreciable_base / self.useful_life_months).quantize(MONEY)

    @property
    def unit_depreciation(self):
        if not self.total_units:
            return Decimal('0.000000')
        return (self.depreciable_base / self.total_units).quantize(Decimal('0.000001'))

    @property
    def net_book_value(self):
        return (Decimal(self.cost or 0) - Decimal(self.accumulated_depreciation or 0)).quantize(MONEY)

    def remaining_depreciable(self):
        return max(self.depreciable_base - Decimal(self.accumulated_depreciation or 0), Decimal('0.00'))


class AssetDelivery(models.Model):
    """领用交付（对标 A_Asset_Delivery）：资产交付员工使用与归还。"""

    class Status(models.TextChoices):
        DELIVERED = 'delivered', '已领用'
        RETURNED = 'returned', '已归还'

    code = models.CharField(max_length=50, unique=True, verbose_name='交付单号')
    asset = models.ForeignKey(
        Asset, on_delete=models.PROTECT, related_name='deliveries', verbose_name='资产',
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='asset_deliveries', verbose_name='领用人',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='asset_deliveries', verbose_name='部门',
    )
    delivery_date = models.DateField(verbose_name='领用日期')
    expected_return_date = models.DateField(null=True, blank=True, verbose_name='预计归还')
    returned_at = models.DateField(null=True, blank=True, verbose_name='实际归还')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DELIVERED, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '资产领用'
        verbose_name_plural = '资产领用'
        ordering = ['-delivery_date', '-id']

    def __str__(self):
        return f'{self.code} {self.asset.code}->{self.employee_id}'


class AssetRegistration(models.Model):
    """资产注册/保修（对标 A_Registration）。"""

    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name='registrations', verbose_name='资产',
    )
    registration_no = models.CharField(max_length=80, verbose_name='注册/保修编号')
    registration_date = models.DateField(verbose_name='注册日期')
    expiry_date = models.DateField(null=True, blank=True, verbose_name='保修到期')
    provider = models.CharField(max_length=100, blank=True, default='', verbose_name='服务商')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '资产注册'
        verbose_name_plural = '资产注册'
        ordering = ['-registration_date']
        constraints = [
            models.UniqueConstraint(
                fields=['asset', 'registration_no'], name='uniq_asset_registration_no',
            ),
        ]

    def __str__(self):
        return f'{self.asset.code}:{self.registration_no}'


class DepreciationRun(DocumentModel):
    """月度折旧计提单（doc_type=asset_depreciation）。"""

    doc_type = 'asset_depreciation'
    approval_doc_type = 'asset_depreciation'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='计提单号')
    period = models.CharField(max_length=6, verbose_name='计提期间(YYYYMM)')
    doc_date = models.DateField(verbose_name='业务日期')
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='计提合计')
    line_count = models.PositiveIntegerField(default=0, verbose_name='资产数')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='depreciation_runs', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='depreciation_runs', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='depreciation_runs_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '折旧计提单'
        verbose_name_plural = '折旧计提单'
        ordering = ['-period', '-id']
        constraints = [
            models.UniqueConstraint(fields=['period'], name='uniq_depreciation_period'),
        ]

    def __str__(self):
        return f'{self.code}（{self.period}）'

    def approval_context(self):
        return {'amount': str(self.total_amount), 'period': self.period}

    def after_complete(self, **kwargs):
        for line in self.lines.select_related('asset'):
            Asset.objects.filter(pk=line.asset_id).update(
                accumulated_depreciation=line.accumulated_after,
                last_depreciation_period=self.period,
                depreciated_months=F('depreciated_months') + 1,
            )

    def _rollback(self):
        for line in self.lines.select_related('asset'):
            asset = line.asset
            Asset.objects.filter(pk=line.asset_id).update(
                accumulated_depreciation=line.accumulated_before,
                last_depreciation_period='',
                depreciated_months=max(0, (asset.depreciated_months or 0) - 1),
            )

    def after_void(self, **kwargs):
        self._rollback()

    def after_reverse(self, **kwargs):
        self._rollback()
        from .posting import reverse_depreciation_fact

        reverse_depreciation_fact(self)


class DepreciationLine(models.Model):
    run = models.ForeignKey(
        DepreciationRun, on_delete=models.CASCADE, related_name='lines', verbose_name='计提单',
    )
    asset = models.ForeignKey(
        Asset, on_delete=models.PROTECT, related_name='depreciation_lines', verbose_name='资产',
    )
    method = models.CharField(max_length=20, verbose_name='折旧方法')
    units = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='本期工作量',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='本期折旧')
    accumulated_before = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='期初累计',
    )
    accumulated_after = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='期末累计',
    )

    class Meta:
        verbose_name = '折旧明细'
        verbose_name_plural = '折旧明细'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['run', 'asset'], name='uniq_depreciation_asset'),
        ]

    def __str__(self):
        return f'{self.asset.code} {self.amount}'


class AssetRetirement(DocumentModel):
    """资产处置（doc_type=asset_retirement）：处置收入与账面净值差额计入损益。"""

    doc_type = 'asset_retirement'
    approval_doc_type = 'asset_retirement'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='处置单号')
    asset = models.ForeignKey(
        Asset, on_delete=models.PROTECT, related_name='retirements', verbose_name='资产',
    )
    doc_date = models.DateField(verbose_name='处置日期')
    proceeds = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='处置收入',
    )
    cost_snapshot = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='原值快照',
    )
    accumulated_snapshot = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='累计折旧快照',
    )
    gain_loss = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='处置损益（正=收益）',
    )
    reason = models.CharField(max_length=300, blank=True, default='', verbose_name='处置原因')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='asset_retirements', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='asset_retirements', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='asset_retirements_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '资产处置'
        verbose_name_plural = '资产处置'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.asset.code}）'

    def approval_context(self):
        return {'amount': str(self.proceeds), 'asset_id': self.asset_id}

    def before_complete(self, **kwargs):
        asset = self.asset
        if asset.status != Asset.Status.IN_SERVICE:
            raise ValueError('仅在用资产可以处置')
        if asset.retirements.exclude(pk=self.pk).filter(
            doc_status__in=('CO', 'IP'),
        ).exists():
            raise ValueError('该资产已有处置中的单据')
        self.cost_snapshot = Decimal(asset.cost or 0)
        self.accumulated_snapshot = Decimal(asset.accumulated_depreciation or 0)
        self.gain_loss = (
            Decimal(self.proceeds or 0) + self.accumulated_snapshot - self.cost_snapshot
        ).quantize(MONEY)

    def after_complete(self, **kwargs):
        Asset.objects.filter(pk=self.asset_id).update(
            status=Asset.Status.RETIRED,
            retired_date=self.doc_date,
            accumulated_depreciation=self.accumulated_snapshot,
        )

    def after_void(self, **kwargs):
        Asset.objects.filter(pk=self.asset_id).update(
            status=Asset.Status.IN_SERVICE, retired_date=None,
        )

    def after_reverse(self, **kwargs):
        self.after_void()
        from .posting import reverse_retirement_fact

        reverse_retirement_fact(self)
