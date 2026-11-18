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


class TaxCategory(models.Model):
    """税组（对标 C_TaxCategory）：商品/单据按税组归类，申报按组汇总。"""

    code = models.CharField(max_length=20, unique=True, verbose_name='税组编码')
    name = models.CharField(max_length=50, verbose_name='税组名称')
    description = models.CharField(max_length=200, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '税组'
        verbose_name_plural = '税组'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class Tax(models.Model):
    """税种/税率（对标 C_Tax）：按纳税人身份默认带出，支持有效期与销/进项标识。"""

    class Type(models.TextChoices):
        SALES = 'sales', '销项税'
        PURCHASE = 'purchase', '进项税'
        BOTH = 'both', '销项/进项'

    code = models.CharField(max_length=20, unique=True, verbose_name='税率码')
    name = models.CharField(max_length=50, verbose_name='名称')
    rate = models.DecimalField(max_digits=6, decimal_places=4, verbose_name='税率')
    taxpayer_type = models.CharField(max_length=20, choices=AccountingProfile.Taxpayer.choices, verbose_name='适用纳税人身份')
    category = models.ForeignKey(
        TaxCategory, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='taxes', verbose_name='税组',
    )
    tax_type = models.CharField(
        max_length=10, choices=Type.choices, default=Type.BOTH, verbose_name='税种方向',
    )
    valid_from = models.DateField(null=True, blank=True, verbose_name='生效日期')
    valid_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    sort = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '税种'
        verbose_name_plural = '税种'
        ordering = ['taxpayer_type', 'sort', 'id']
        db_table = 'finance_taxrate'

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
    mall_order = models.OneToOneField(
        'orders.Order', on_delete=models.CASCADE, null=True, blank=True,
        related_name='receivable', verbose_name='商城订单',
        help_text='M3 遗留第 6 项：商城已收款订单交付后生成的应收（业务台账口径，不重复过账）',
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
    dunning_level = models.PositiveSmallIntegerField(default=0, verbose_name='催收级别')
    last_dunned_at = models.DateTimeField(null=True, blank=True, verbose_name='最近催收时间')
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
    bank_account = models.ForeignKey(
        'BankAccount', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='payments', verbose_name='银行账户',
    )
    fund = models.ForeignKey(
        'finance.Fund', null=True, blank=True, on_delete=models.PROTECT,
        related_name='payments', verbose_name='专款基金',
    )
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
        from accounting.budget import active_budget_exists, check_entries
        from accounting.services import AccountingError
        from common_doc.exceptions import DocActionError

        if active_budget_exists(self.schema_id, self.doc_date.year):
            from .posting import _payment_entries

            rate = Decimal('1')
            if self.currency_id != self.schema.currency_id:
                rate = Decimal(self.conversion_rate or 1)
            try:
                check_entries(
                    schema=self.schema,
                    date_acct=self.doc_date,
                    entries=_payment_entries(self),
                    doc_type=self.doc_type,
                    doc_id=self.pk,
                    doc_no=self.doc_no,
                    description=self.note or '',
                    default_org=self.org,
                    conversion_rate=rate,
                )
            except AccountingError as exc:
                raise DocActionError(
                    str(exc), code='payment_budget_blocked', field='doc_status',
                ) from exc

    def after_complete(self, operator=None, **kwargs):
        from .services import apply_payment_balances

        apply_payment_balances(self)
        if self.fund_id:
            from .fund_services import use_fund_for_payment

            use_fund_for_payment(self, operator=operator)

    def after_reverse(self, operator=None, **kwargs):
        from common_doc.doc_status import Posted

        from .posting import reverse_payment
        from .services import unapply_payment_balances

        if self.fund_id:
            from .fund_services import release_fund_for_payment

            release_fund_for_payment(self)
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


class Bank(models.Model):
    """银行主数据（对标 C_Bank）。"""

    code = models.CharField(max_length=20, unique=True, verbose_name='银行编码')
    name = models.CharField(max_length=100, verbose_name='银行名称')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '银行'
        verbose_name_plural = '银行'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class BankAccount(models.Model):
    """银行账户（对标 C_BankAccount）：余额过账到指定明细科目。"""

    code = models.CharField(max_length=32, unique=True, verbose_name='账户编码')
    name = models.CharField(max_length=100, verbose_name='账户名称')
    bank = models.ForeignKey(
        Bank, on_delete=models.PROTECT, related_name='accounts', verbose_name='开户银行',
    )
    account_no = models.CharField(max_length=64, blank=True, default='', verbose_name='银行账号')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='bank_accounts', verbose_name='币种',
    )
    gl_account = models.ForeignKey(
        'accounting.Account', on_delete=models.PROTECT,
        related_name='bank_accounts', verbose_name='银行存款科目',
    )
    opening_balance = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='期初余额',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='bank_accounts', verbose_name='所属组织',
    )
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银行账户'
        verbose_name_plural = '银行账户'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.account_no}）'

    @property
    def book_balance(self):
        """账面余额：期初 + 已过账且未冲销收付款（收款为流入、付款为流出）。"""
        from django.db.models import Sum

        from common_doc.doc_status import DocStatus

        active = (DocStatus.COMPLETED, DocStatus.CLOSED)
        inflow = self.payments.filter(
            direction=Payment.Direction.RECEIVE, posted='Y', doc_status__in=active,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        outflow = self.payments.filter(
            direction=Payment.Direction.PAY, posted='Y', doc_status__in=active,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        return Decimal(self.opening_balance or 0) + inflow - outflow


class BankStatement(models.Model):
    """银行对账单（对标 C_BankStatement）：导入 → 自动/手工匹配收付款 → 调节表。"""

    class Status(models.TextChoices):
        IMPORTED = 'imported', '已导入'
        PARTIAL = 'partial', '部分匹配'
        RECONCILED = 'reconciled', '已对账'

    statement_no = models.CharField(max_length=50, unique=True, verbose_name='对账单号')
    bank_account = models.ForeignKey(
        BankAccount, on_delete=models.CASCADE,
        related_name='statements', verbose_name='银行账户',
    )
    statement_date = models.DateField(verbose_name='对账日期')
    begin_balance = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='期初余额',
    )
    end_balance = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='期末余额',
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.IMPORTED, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='bank_statements', verbose_name='导入人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银行对账单'
        verbose_name_plural = '银行对账单'
        ordering = ['-statement_date', '-id']

    def __str__(self):
        return f'{self.statement_no}（{self.bank_account.name}）'

    @property
    def deposits_total(self):
        return sum((line.deposit_amount for line in self.lines.all()), Decimal('0'))

    @property
    def withdrawals_total(self):
        return sum((line.withdrawal_amount for line in self.lines.all()), Decimal('0'))

    def refresh_status(self, save=True):
        lines = list(self.lines.all())
        if not lines:
            status = self.Status.IMPORTED
        elif all(line.match_status != BankStatementLine.MatchStatus.UNMATCHED for line in lines):
            status = self.Status.RECONCILED
        elif any(line.match_status != BankStatementLine.MatchStatus.UNMATCHED for line in lines):
            status = self.Status.PARTIAL
        else:
            status = self.Status.IMPORTED
        self.status = status
        if save:
            self.save(update_fields=['status', 'updated_at'])
        return status

    def reconciliation(self):
        """未达账项调节表：账面余额 ± 未达收付 = 银行对账单期末余额。"""
        lines = list(self.lines.all())
        unmatched_deposits = sum(
            (line.deposit_amount for line in lines
             if line.match_status == BankStatementLine.MatchStatus.UNMATCHED),
            Decimal('0'),
        )
        unmatched_withdrawals = sum(
            (line.withdrawal_amount for line in lines
             if line.match_status == BankStatementLine.MatchStatus.UNMATCHED),
            Decimal('0'),
        )
        book_balance = self.bank_account.book_balance
        adjusted_book = book_balance + unmatched_deposits - unmatched_withdrawals
        return {
            'book_balance': book_balance,
            'unmatched_deposits': unmatched_deposits,
            'unmatched_withdrawals': unmatched_withdrawals,
            'adjusted_book_balance': adjusted_book,
            'statement_end_balance': self.end_balance,
            'difference': self.end_balance - adjusted_book,
            'matched_count': sum(
                1 for line in lines
                if line.match_status == BankStatementLine.MatchStatus.MATCHED
            ),
            'unmatched_count': sum(
                1 for line in lines
                if line.match_status == BankStatementLine.MatchStatus.UNMATCHED
            ),
        }


class BankStatementLine(models.Model):
    """对账单明细：deposit=银行流入（对应收款），withdrawal=银行流出（对应付款）。"""

    class MatchStatus(models.TextChoices):
        UNMATCHED = 'unmatched', '未匹配'
        MATCHED = 'matched', '已匹配'
        IGNORED = 'ignored', '已忽略'

    statement = models.ForeignKey(
        BankStatement, on_delete=models.CASCADE,
        related_name='lines', verbose_name='对账单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    value_date = models.DateField(verbose_name='交易日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    reference = models.CharField(max_length=100, blank=True, default='', verbose_name='银行流水号')
    deposit_amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='收入金额',
    )
    withdrawal_amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='支出金额',
    )
    match_status = models.CharField(
        max_length=12, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED,
        verbose_name='匹配状态',
    )
    payment = models.ForeignKey(
        Payment, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='statement_lines', verbose_name='匹配收付款',
    )
    matched_at = models.DateTimeField(null=True, blank=True, verbose_name='匹配时间')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '对账单明细'
        verbose_name_plural = '对账单明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.statement.statement_no}-{self.line_no}'

    @property
    def amount(self):
        return self.deposit_amount or self.withdrawal_amount

    @property
    def direction(self):
        """对账单方向：收入→收款（receive），支出→付款（pay）。"""
        return Payment.Direction.RECEIVE if self.deposit_amount else Payment.Direction.PAY


class CashBook(models.Model):
    """现金日记账账户（对标 C_CashBook）：余额过账到指定现金科目。"""

    code = models.CharField(max_length=32, unique=True, verbose_name='现金账户编码')
    name = models.CharField(max_length=100, verbose_name='现金账户名称')
    gl_account = models.ForeignKey(
        'accounting.Account', on_delete=models.PROTECT,
        related_name='cash_books', verbose_name='现金科目',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='cash_books', verbose_name='币种',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cash_books', verbose_name='所属组织',
    )
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '现金账户'
        verbose_name_plural = '现金账户'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class Cash(DocumentModel):
    """现金单据（对标 C_Cash）：一次现金收付流水，过账到现金账户科目。"""

    doc_type = 'cash'

    objects = scoped_manager('created_by', None, 'org')

    doc_no = models.CharField(max_length=50, unique=True, verbose_name='单号')
    doc_date = models.DateField(verbose_name='业务日期')
    period = models.ForeignKey(
        'accounting.Period', null=True, blank=True, on_delete=models.PROTECT,
        related_name='cash_documents', verbose_name='会计期间',
    )
    schema = models.ForeignKey(
        'accounting.AcctSchema', null=True, blank=True, on_delete=models.PROTECT,
        related_name='cash_documents', verbose_name='会计方案',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.PROTECT,
        related_name='cash_documents', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    cash_book = models.ForeignKey(
        CashBook, on_delete=models.PROTECT, related_name='documents', verbose_name='现金账户',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cash_documents', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cash_documents', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '现金单据'
        verbose_name_plural = '现金单据'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.cash_book.name}）'

    @property
    def inflow(self):
        return sum((line.amount for line in self.lines.all() if line.kind == CashLine.Kind.IN), Decimal('0'))

    @property
    def outflow(self):
        return sum((line.amount for line in self.lines.all() if line.kind == CashLine.Kind.OUT), Decimal('0'))

    def before_complete(self, operator=None, **ctx):
        from common_doc.exceptions import DocActionError

        from .services import CashError, validate_cash

        try:
            validate_cash(self)
        except CashError as exc:
            raise DocActionError(str(exc), code='cash_not_postable', field='lines') from exc

    def after_reverse(self, operator=None, **ctx):
        from .posting import reverse_cash

        reverse_cash(self)


class CashLine(models.Model):
    """现金明细：kind=in 借现金/贷对方科目，kind=out 借对方科目/贷现金。"""

    class Kind(models.TextChoices):
        IN = 'in', '现金收入'
        OUT = 'out', '现金支出'

    cash = models.ForeignKey(
        Cash, on_delete=models.CASCADE, related_name='lines', verbose_name='现金单据',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    kind = models.CharField(max_length=4, choices=Kind.choices, verbose_name='方向')
    account = models.ForeignKey(
        'accounting.Account', on_delete=models.PROTECT,
        related_name='cash_lines', verbose_name='对方科目',
    )
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='金额')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cash_lines', verbose_name='往来单位',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '现金明细'
        verbose_name_plural = '现金明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.cash.doc_no}-{self.line_no}'


class InvoiceTax(models.Model):
    """发票税额行（对标 C_InvoiceTax）：按税种/税率汇总，编制税务申报。"""

    invoice = models.ForeignKey(
        'accounting.Invoice', on_delete=models.CASCADE,
        related_name='tax_lines', verbose_name='发票',
    )
    tax = models.ForeignKey(
        Tax, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_taxes', verbose_name='税种',
    )
    rate = models.DecimalField(max_digits=6, decimal_places=4, verbose_name='税率')
    base_amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='计税金额')
    tax_amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='税额')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '发票税额'
        verbose_name_plural = '发票税额'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(
                fields=['invoice', 'tax', 'rate'], name='uniq_invoice_tax_rate',
            ),
        ]

    def __str__(self):
        return f'{self.invoice.doc_no} 税额 {self.tax_amount}'


class TaxDeclaration(models.Model):
    """税务申报（对标 C_TaxDeclaration）：按期间+销/进项汇总，销项-进项=应纳。"""

    class Type(models.TextChoices):
        OUTPUT = 'output', '销项税'
        INPUT = 'input', '进项税'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        FILED = 'filed', '已申报'

    period = models.ForeignKey(
        'accounting.Period', on_delete=models.PROTECT,
        related_name='tax_declarations', verbose_name='会计期间',
    )
    declaration_type = models.CharField(max_length=10, choices=Type.choices, verbose_name='申报类型')
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    taxable_amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='计税金额合计',
    )
    tax_amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='税额合计',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    filed_at = models.DateTimeField(null=True, blank=True, verbose_name='申报时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='tax_declarations', verbose_name='编制人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '税务申报'
        verbose_name_plural = '税务申报'
        ordering = ['-period__year', '-period__period_no']
        constraints = [
            models.UniqueConstraint(
                fields=['period', 'declaration_type'], name='uniq_tax_declaration_period_type',
            ),
        ]

    def __str__(self):
        return f'{self.period} {self.get_declaration_type_display()} {self.tax_amount}'


class TaxDeclarationLine(models.Model):
    """申报明细：按税种/税率汇总计税金额与税额。"""

    declaration = models.ForeignKey(
        TaxDeclaration, on_delete=models.CASCADE,
        related_name='lines', verbose_name='申报单',
    )
    tax = models.ForeignKey(
        Tax, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='declaration_lines', verbose_name='税种',
    )
    rate = models.DecimalField(max_digits=6, decimal_places=4, verbose_name='税率')
    base_amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='计税金额')
    tax_amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='税额')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '申报明细'
        verbose_name_plural = '申报明细'
        ordering = ['id']

    def __str__(self):
        return f'{self.declaration} 税率 {self.rate}'


class Dunning(models.Model):
    """催收级别（对标 C_Dunning）：按逾期天数分档，费用/利息按未结金额百分比计。"""

    code = models.CharField(max_length=20, unique=True, verbose_name='级别编码')
    name = models.CharField(max_length=100, verbose_name='级别名称')
    level = models.PositiveSmallIntegerField(unique=True, verbose_name='级别序号')
    days_from = models.PositiveIntegerField(default=1, verbose_name='逾期起（天）')
    days_to = models.PositiveIntegerField(null=True, blank=True, verbose_name='逾期止（天）')
    fee_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, verbose_name='催收费用率（%）',
    )
    interest_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, verbose_name='逾期利息率（%）',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '催收级别'
        verbose_name_plural = '催收级别'
        ordering = ['level']

    def __str__(self):
        return f'{self.name}（逾期 {self.days_from} 天起）'


class DunningRun(models.Model):
    """催收批次（对标 C_DunningRun）：一次批量生成催收函。"""

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='批次号')
    run_date = models.DateField(verbose_name='执行日期')
    as_of_date = models.DateField(verbose_name='账龄截止日')
    dunning = models.ForeignKey(
        Dunning, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='runs', verbose_name='催收级别',
    )
    total_amount = models.DecimalField(max_digits=16, decimal_places=2, default=0, verbose_name='催收金额')
    total_fee = models.DecimalField(max_digits=16, decimal_places=2, default=0, verbose_name='催收费用')
    total_interest = models.DecimalField(max_digits=16, decimal_places=2, default=0, verbose_name='逾期利息')
    line_count = models.PositiveIntegerField(default=0, verbose_name='单据数')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='dunning_runs', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='dunning_runs_created', verbose_name='执行人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '催收批次'
        verbose_name_plural = '催收批次'
        ordering = ['-run_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.line_count} 单）'


class DunningRunLine(models.Model):
    """催收明细（对标 C_DunningRunEntry）：快照往来单位/单号/金额，保留函件正文。"""

    run = models.ForeignKey(
        DunningRun, on_delete=models.CASCADE,
        related_name='lines', verbose_name='催收批次',
    )
    receivable = models.ForeignKey(
        Receivable, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='dunning_lines', verbose_name='应收单',
    )
    partner_name = models.CharField(max_length=100, verbose_name='往来单位')
    doc_no = models.CharField(max_length=50, blank=True, default='', verbose_name='应收单号')
    due_date = models.DateField(null=True, blank=True, verbose_name='到期日')
    days_overdue = models.PositiveIntegerField(default=0, verbose_name='逾期天数')
    level = models.PositiveSmallIntegerField(default=0, verbose_name='催收级别')
    open_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='未结金额')
    fee = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='催收费用')
    interest = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='逾期利息')
    letter_text = models.TextField(blank=True, default='', verbose_name='催收函正文')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '催收明细'
        verbose_name_plural = '催收明细'
        ordering = ['id']

    def __str__(self):
        return f'{self.doc_no} {self.partner_name} {self.open_amount}'


class Fund(models.Model):
    """专款基金（spec §5.8）：限定用途/往来单位/期间/组织的专项资金。

    基金余额由付款核销占用；付款必须满足基金限制（方向、币种、期间、
    往来单位、组织与剩余额度），冲销付款时自动释放占用。
    """

    class Status(models.TextChoices):
        ACTIVE = 'active', '启用'
        CLOSED = 'closed', '已关闭'

    code = models.CharField(max_length=32, unique=True, verbose_name='基金编码')
    name = models.CharField(max_length=100, verbose_name='基金名称')
    purpose = models.CharField(max_length=300, blank=True, default='', verbose_name='用途说明')
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='基金总额')
    used_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='已使用')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='funds', verbose_name='币种',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='funds', verbose_name='限定组织',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.PROTECT,
        related_name='funds', verbose_name='限定往来单位',
    )
    date_from = models.DateField(null=True, blank=True, verbose_name='启用日期')
    date_to = models.DateField(null=True, blank=True, verbose_name='截止日期')
    status = models.CharField(
        max_length=8, choices=Status.choices, default=Status.ACTIVE, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='funds_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '专款基金'
        verbose_name_plural = '专款基金'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.code} {self.name}（{self.total_amount}）'

    @property
    def remaining(self):
        return self.total_amount - self.used_amount


class FundUsage(models.Model):
    """基金占用流水：一笔付款对应一条，付款冲销时删除并回退余额。"""

    fund = models.ForeignKey(
        Fund, on_delete=models.PROTECT,
        related_name='usages', verbose_name='基金',
    )
    payment = models.OneToOneField(
        Payment, null=True, blank=True, on_delete=models.CASCADE,
        related_name='fund_usage', verbose_name='付款单',
    )
    doc_no = models.CharField(max_length=50, blank=True, default='', verbose_name='单号')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='占用金额')
    usage_date = models.DateField(verbose_name='占用日期')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='fund_usages_created', verbose_name='经办人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '基金占用'
        verbose_name_plural = '基金占用'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.fund.code} {self.doc_no} {self.amount}'


class PaymentTerm(models.Model):
    """账期（对标 C_PaymentTerm）：净到期天数 + 可选现金折扣，M3 订单/发票引用。"""

    code = models.CharField(max_length=32, unique=True, verbose_name='账期编码')
    name = models.CharField(max_length=64, verbose_name='名称')
    net_days = models.PositiveIntegerField(default=0, verbose_name='净到期天数')
    discount_days = models.PositiveIntegerField(
        default=0, verbose_name='折扣天数',
        help_text='提前付款享受折扣的天数；0 表示无现金折扣',
    )
    discount_percent = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='现金折扣百分比',
        help_text='例如 2 表示 2%',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '账期'
        verbose_name_plural = '账期'
        ordering = ['net_days', 'code']

    def __str__(self):
        return f'{self.name}（{self.code}）'

    @property
    def label(self):
        if self.discount_days and self.discount_percent:
            return f'{self.net_days} 天，{self.discount_days} 天内 {self.discount_percent}% 折扣'
        return f'净 {self.net_days} 天'

