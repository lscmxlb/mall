from decimal import Decimal

from django.conf import settings
from django.db import models

from common_doc.models import DocumentModel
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
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT, null=True, blank=True,
        related_name='payables', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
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

    @property
    def open_amount(self):
        return self.outstanding

    @property
    def is_paid(self):
        return self.paid_amount >= self.amount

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


class Receivable(models.Model):
    """应收账款：销售发票过账时生成，收款核销冲减。"""

    class Status(models.TextChoices):
        UNPAID = 'unpaid', '未收款'
        PARTIAL = 'partial', '部分收款'
        PAID = 'paid', '已收清'

    objects = scoped_manager('created_by', None, 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='应收单号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='receivables', verbose_name='往来单位',
    )
    sales_invoice = models.OneToOneField(
        'accounting.Invoice', on_delete=models.CASCADE, null=True, blank=True,
        related_name='receivable', verbose_name='销售发票',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='应收金额')
    received_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='已收金额')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT, null=True, blank=True,
        related_name='receivables', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNPAID, verbose_name='状态')
    due_date = models.DateField(null=True, blank=True, verbose_name='到期日')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='receivables', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='receivables', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '应收账款'
        verbose_name_plural = '应收账款'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['partner', 'status'], name='idx_receivable_partner_status')]

    def __str__(self):
        return f'{self.code}（{self.partner.name} {self.amount}）'

    @property
    def open_amount(self):
        return self.amount - self.received_amount

    @property
    def outstanding(self):
        return self.open_amount

    @property
    def is_paid(self):
        return self.received_amount >= self.amount

    def refresh_status(self, save=True):
        if self.received_amount <= 0:
            self.status = self.Status.UNPAID
        elif self.received_amount < self.amount:
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.PAID
        if save:
            self.save(update_fields=['status', 'updated_at'])
        return self.status


class Payment(DocumentModel):
    """统一收付款单据（收款/付款/预收/预付）：未核销部分挂预收/预付科目。"""

    doc_type = 'payment'

    class Direction(models.TextChoices):
        RECEIVE = 'receive', '收款'
        PAY = 'pay', '付款'

    class Method(models.TextChoices):
        BANK = 'bank', '银行转账'
        CASH = 'cash', '现金'
        OTHER = 'other', '其他'

    objects = scoped_manager('created_by', None, 'org')

    doc_no = models.CharField(max_length=50, unique=True, verbose_name='单号')
    direction = models.CharField(max_length=10, choices=Direction.choices, verbose_name='方向')
    doc_date = models.DateField(verbose_name='业务日期')
    period = models.ForeignKey(
        'accounting.Period', on_delete=models.PROTECT, null=True, blank=True,
        related_name='payments', verbose_name='会计期间',
    )
    schema = models.ForeignKey(
        'accounting.AcctSchema', on_delete=models.PROTECT, null=True, blank=True,
        related_name='payments', verbose_name='会计方案',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT, null=True, blank=True,
        related_name='payments', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='payments', verbose_name='往来单位',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='金额')
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.BANK, verbose_name='结算方式')
    reference = models.CharField(max_length=100, blank=True, default='', verbose_name='外部流水号')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    applied = models.BooleanField(default=False, verbose_name='已核销记账')
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='payments', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='finance_payments', verbose_name='经办人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '收付款'
        verbose_name_plural = '收付款'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.doc_no}（{self.get_direction_display()} {self.amount}）'

    def before_complete(self, operator=None, **kwargs):
        validate_payment(self)

    def after_complete(self, operator=None, **kwargs):
        from .services import apply_payment_balances

        apply_payment_balances(self)

    def after_reverse(self, operator=None, **kwargs):
        from common_doc.doc_status import Posted

        from .posting import reverse_payment
        from .services import unapply_payment_balances

        unapply_payment_balances(self)
        if self.posted == Posted.POSTED:
            reverse_payment(self)

    @property
    def allocated_amount(self):
        return sum((row.amount for row in self.allocations.all()), Decimal('0'))

    @property
    def unallocated_amount(self):
        return self.amount - self.allocated_amount


class PaymentAllocate(models.Model):
    """收付款核销行：一笔收/付款可核销多张应收/应付。"""

    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, related_name='allocations', verbose_name='收付款',
    )
    receivable = models.ForeignKey(
        Receivable, on_delete=models.CASCADE, null=True, blank=True,
        related_name='payment_allocations', verbose_name='应收账款',
    )
    payable = models.ForeignKey(
        Payable, on_delete=models.CASCADE, null=True, blank=True,
        related_name='payment_allocations', verbose_name='应付账款',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='核销金额')
    discount_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='折扣金额',
    )
    fx_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='汇兑差额（本位币）',
    )
    applied = models.BooleanField(default=False, verbose_name='已回写余额')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '核销明细'
        verbose_name_plural = '核销明细'
        ordering = ['id']

    def __str__(self):
        target = self.receivable or self.payable
        return f'{self.payment.doc_no} → {target} 核销 {self.amount}'


class Allocation(DocumentModel):
    """手工核销单：无资金往来的单据对冲（应收↔应付、折扣/汇差调整）。"""

    doc_type = 'allocation'

    objects = scoped_manager('created_by', None, 'org')

    doc_no = models.CharField(max_length=50, unique=True, verbose_name='核销单号')
    doc_date = models.DateField(verbose_name='业务日期')
    period = models.ForeignKey(
        'accounting.Period', on_delete=models.PROTECT, null=True, blank=True,
        related_name='allocations', verbose_name='会计期间',
    )
    schema = models.ForeignKey(
        'accounting.AcctSchema', on_delete=models.PROTECT, null=True, blank=True,
        related_name='allocations', verbose_name='会计方案',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT, null=True, blank=True,
        related_name='allocations', verbose_name='币种',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='allocations', verbose_name='往来单位',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    applied = models.BooleanField(default=False, verbose_name='已核销记账')
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='allocations', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='allocations', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '核销单'
        verbose_name_plural = '核销单'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.doc_no}（{self.partner.name}）'

    def before_complete(self, operator=None, **kwargs):
        validate_allocation(self)

    def after_complete(self, operator=None, **kwargs):
        from .services import apply_allocation_balances

        apply_allocation_balances(self)

    def after_reverse(self, operator=None, **kwargs):
        from common_doc.doc_status import Posted

        from .posting import reverse_allocation
        from .services import unapply_allocation_balances

        unapply_allocation_balances(self)
        if self.posted == Posted.POSTED:
            reverse_allocation(self)


class AllocationLine(models.Model):
    """核销单行：应收行贷记冲减、应付行借记冲减，两侧合计须相等。"""

    allocation = models.ForeignKey(
        Allocation, on_delete=models.CASCADE, related_name='lines', verbose_name='核销单',
    )
    receivable = models.ForeignKey(
        Receivable, on_delete=models.PROTECT, null=True, blank=True,
        related_name='allocation_lines', verbose_name='应收账款',
    )
    payable = models.ForeignKey(
        Payable, on_delete=models.PROTECT, null=True, blank=True,
        related_name='allocation_lines', verbose_name='应付账款',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='核销金额')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '核销单行'
        verbose_name_plural = '核销单行'
        ordering = ['id']

    def __str__(self):
        return f'{self.allocation.doc_no} 核销 {self.amount}'


def validate_payment(payment, *, check_open=True):
    """收付款完整性：方向/核销行归属/额度/未核销余额。

    过账阶段余额已回写（after_complete 先于过账），此时只校验单据自身一致性。
    """
    if payment.amount is None or payment.amount <= 0:
        raise ValueError('收付款金额必须大于 0')
    rows = list(payment.allocations.all())
    total = sum((row.amount for row in rows), Decimal('0'))
    if total > payment.amount:
        raise ValueError(f'核销金额合计 {total} 超出收付款金额 {payment.amount}')
    for row in rows:
        if row.amount <= 0:
            raise ValueError('核销金额必须大于 0')
        if row.discount_amount < 0:
            raise ValueError('折扣金额不能为负数')
        if row.receivable_id and row.payable_id:
            raise ValueError('核销行不能同时关联应收与应付')
        if payment.direction == Payment.Direction.RECEIVE:
            if not row.receivable_id:
                raise ValueError('收款只能核销应收账款')
            if row.receivable.partner_id != payment.partner_id:
                raise ValueError('核销的应收单与收付款往来单位不一致')
            if check_open and row.amount + row.discount_amount > row.receivable.open_amount:
                raise ValueError(f'应收 {row.receivable.code} 核销金额超出未收金额')
        else:
            if not row.payable_id:
                raise ValueError('付款只能核销应付账款')
            if row.payable.partner_id != payment.partner_id:
                raise ValueError('核销的应付单与收付款往来单位不一致')
            if check_open and row.amount + row.discount_amount > row.payable.open_amount:
                raise ValueError(f'应付 {row.payable.code} 核销金额超出未付金额')
    return total


def validate_allocation(allocation, *, check_open=True):
    lines = list(allocation.lines.select_related('receivable', 'payable'))
    if not lines:
        raise ValueError('核销单至少需要一行')
    debit_total = credit_total = Decimal('0')
    for line in lines:
        if line.amount is None or line.amount <= 0:
            raise ValueError('核销金额必须大于 0')
        if line.receivable_id and line.payable_id:
            raise ValueError('核销行不能同时关联应收与应付')
        if not line.receivable_id and not line.payable_id:
            raise ValueError('核销行必须关联应收或应付')
        target = line.receivable or line.payable
        if target.partner_id != allocation.partner_id:
            raise ValueError('核销单往来单位与单据不一致')
        if check_open and line.amount > target.open_amount:
            raise ValueError(f'{target.code} 核销金额超出未结金额')
        if line.payable_id:
            debit_total += line.amount
        else:
            credit_total += line.amount
    if debit_total != credit_total:
        raise ValueError(f'核销单借贷不平衡：应付 {debit_total} ≠ 应收 {credit_total}')
    return lines
