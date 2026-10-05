from django.db import models


class AccountingProfile(models.Model):
    """租户会计档案（D10），每租户一条；开账后关键字段锁定。"""

    class Taxpayer(models.TextChoices):
        SMALL_SCALE = 'small_scale', '小规模纳税人'
        GENERAL = 'general', '一般纳税人'

    class Costing(models.TextChoices):
        MOVING_AVERAGE = 'moving_average', '移动加权平均'
        FIFO = 'fifo', '先进先出'

    class Status(models.TextChoices):
        NOT_OPENED = 'not_opened', '未开账'
        OPENED = 'opened', '已开账'

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOT_OPENED, verbose_name='状态')
    open_date = models.DateField(null=True, blank=True, verbose_name='建账日期')
    taxpayer_type = models.CharField(max_length=20, choices=Taxpayer.choices, default=Taxpayer.SMALL_SCALE, verbose_name='纳税人身份')
    currency = models.CharField(max_length=10, default='CNY', verbose_name='结算货币')
    costing_method = models.CharField(max_length=20, choices=Costing.choices, default=Costing.MOVING_AVERAGE, verbose_name='成本计价方法')
    opened_at = models.DateTimeField(null=True, blank=True, verbose_name='开账时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '会计档案'
        verbose_name_plural = '会计档案'

    def __str__(self):
        return f'{self.get_status_display()}（建账日期 {self.open_date or "未定"}）'


class TaxRate(models.Model):
    """适用税率表：按纳税人身份默认带出，允许调整；商品级覆盖 Phase 2 落地。"""

    code = models.CharField(max_length=20, unique=True, verbose_name='税率码')
    name = models.CharField(max_length=50, verbose_name='名称')
    rate = models.DecimalField(max_digits=6, decimal_places=4, verbose_name='税率')
    taxpayer_type = models.CharField(max_length=20, choices=AccountingProfile.Taxpayer.choices, verbose_name='适用纳税人身份')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    sort = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '税率'
        verbose_name_plural = '税率'
        ordering = ['taxpayer_type', 'sort', 'id']

    def __str__(self):
        return f'{self.name}（{self.rate}）'


class OpeningInventoryItem(models.Model):
    """期初库存：SKU×仓库×数量×成本（开账前录入）。"""

    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.CASCADE,
        related_name='opening_items', verbose_name='仓库',
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE,
        related_name='opening_items', verbose_name='商品',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, null=True, blank=True,
        related_name='opening_items', verbose_name='SKU',
    )
    quantity = models.PositiveIntegerField(default=0, verbose_name='数量')
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单位成本')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '期初库存'
        verbose_name_plural = '期初库存'
        unique_together = [['warehouse', 'product', 'sku']]

    def __str__(self):
        return f'{self.product} @ {self.warehouse} x {self.quantity}'


class OpeningReceivablePayable(models.Model):
    """期初应收/应付：挂往来单位（D18），开账前录入。"""

    DIRECTION_CHOICES = [
        ('receivable', '应收'),
        ('payable', '应付'),
    ]

    direction = models.CharField(max_length=20, choices=DIRECTION_CHOICES, verbose_name='方向')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='opening_receivable_payables', verbose_name='往来单位',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    note = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '期初应收应付'
        verbose_name_plural = '期初应收应付'

    def __str__(self):
        return f'{self.get_direction_display()} {self.partner.name} {self.amount}'


class OpeningFundItem(models.Model):
    """期初资金余额：现金/银行账户体系 Phase 2 细化，暂用名称。"""

    CATEGORY_CHOICES = [
        ('cash', '现金'),
        ('bank', '银行'),
    ]

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='cash', verbose_name='类别')
    account_name = models.CharField(max_length=100, verbose_name='账户名称')
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='期初余额')
    note = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '期初资金'
        verbose_name_plural = '期初资金'

    def __str__(self):
        return f'{self.get_category_display()} {self.account_name} {self.amount}'
