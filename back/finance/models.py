from django.conf import settings
from django.db import models

from roles.data_scope import scoped_manager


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
    acct_schema = models.ForeignKey(
        'accounting.AcctSchema', on_delete=models.PROTECT, null=True, blank=True,
        related_name='profiles', verbose_name='会计方案',
    )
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


class Payable(models.Model):
    """应付账款：采购收货累计形成（一采单一应付，D9），付款登记冲减。

    金额为累计收货价值（数量×采购单价），首次收货时 D20 取号并按供应商账期
    计算到期日；后续收货累加。付款不得超出未付金额。
    """

    class Status(models.TextChoices):
        UNPAID = 'unpaid', '未付款'
        PARTIAL = 'partial', '部分付款'
        PAID = 'paid', '已付清'

    # 数据权限（M0）：应付/付款沿用采购单的归属（一采单一应付）
    objects = scoped_manager(
        'purchase_order__created_by', 'purchase_order__department', 'purchase_order__org',
    )

    code = models.CharField(max_length=50, unique=True, verbose_name='应付单号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='payables', verbose_name='往来单位',
    )
    purchase_order = models.OneToOneField(
        'purchase.PurchaseOrder', on_delete=models.PROTECT,
        null=True, blank=True, related_name='payable', verbose_name='采购单',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='应付金额')
    paid_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='已付金额')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNPAID, verbose_name='状态')
    due_date = models.DateField(null=True, blank=True, verbose_name='到期日')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '应付账款'
        verbose_name_plural = '应付账款'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.partner.name} {self.amount}）'

    @property
    def outstanding(self):
        return self.amount - self.paid_amount

    def refresh_status(self, save=True):
        if self.paid_amount <= 0:
            self.status = self.Status.UNPAID
        elif self.paid_amount < self.amount:
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.PAID
        if save:
            self.save(update_fields=['status', 'updated_at'])
        return self.status


class PayablePayment(models.Model):
    """付款登记：一笔应付可分多次付款。"""

    METHOD_CHOICES = [
        ('bank', '银行转账'),
        ('cash', '现金'),
        ('other', '其他'),
    ]

    objects = scoped_manager(
        'payable__purchase_order__created_by',
        'payable__purchase_order__department',
        'payable__purchase_order__org',
    )

    payable = models.ForeignKey(
        Payable, on_delete=models.CASCADE,
        related_name='payments', verbose_name='应付账款',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='付款金额')
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='bank', verbose_name='付款方式')
    paid_at = models.DateField(verbose_name='付款日期')
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='payable_payments', verbose_name='经办人',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '付款登记'
        verbose_name_plural = '付款登记'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.payable.code} 付款 {self.amount}'
