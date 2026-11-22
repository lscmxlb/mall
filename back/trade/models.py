"""M6-1 大宗供应链交易 T1：合同、价格指数、付款节点、定金与授信（BULK_TRADE_SPEC §3.1–§3.2）。

与通用 B2B（`sales`）和商城（`orders`）完全独立：本 app 不改造两条既有链路。
金额/数量 Decimal(18,4)，单价 Decimal(18,6)，百分比 Decimal(7,4)，与 Spec §3 一致。
单据契约（状态机）以业务 `status` 为对外口径，`doc_status` 同步到统一七态，
供审批、关闭、作废等通用能力复用。
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import DocumentModel
from roles.data_scope import scoped_manager

MONEY = Decimal('0.0001')
PRICE = Decimal('0.000001')


class PricingMixin(models.Model):
    """合同与行共用的定价字段口径。"""

    class PricingMode(models.TextChoices):
        FIXED = 'fixed', '固定价'
        FLOATING = 'floating', '基准价+升贴水'
        PENDING = 'pending', '暂定价'
        LOCKED = 'locked', '锁价'

    pricing_mode = models.CharField(
        max_length=12, choices=PricingMode.choices, default=PricingMode.FIXED,
        verbose_name='定价模式',
    )
    price_index = models.ForeignKey(
        'trade.PriceIndex', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='基准价指数',
    )
    premium = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='升贴水',
        help_text='浮动价 = 指数采样均价 + 升贴水；可为负',
    )

    class Meta:
        abstract = True


class PriceIndex(models.Model):
    """基准价指数（对标 BULK_TRADE_SPEC §3.1 PriceIndex）：动力煤/玉米等现货指数。"""

    class Source(models.TextChoices):
        MANUAL = 'manual', '手工录入'
        API = 'api', '第三方行情 API'

    code = models.CharField(max_length=32, unique=True, verbose_name='指数编码')
    name = models.CharField(max_length=64, verbose_name='指数名称')
    source = models.CharField(
        max_length=10, choices=Source.choices, default=Source.MANUAL, verbose_name='来源',
    )
    quote_unit = models.CharField(
        max_length=16, blank=True, default='', verbose_name='报价单位',
        help_text='如 元/吨',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_price_indexes', verbose_name='币种',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_price_indexes', verbose_name='计量单位',
    )
    sampling_rule = models.CharField(
        max_length=64, blank=True, default='average',
        verbose_name='采样规则', help_text='average=窗口均价；可扩展 last/weighted',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_indexes', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_indexes_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '价格指数'
        verbose_name_plural = '价格指数'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'

    def clean(self):
        if not (self.code or '').strip():
            raise ValidationError({'code': '指数编码不能为空'})


class PriceQuote(models.Model):
    """指数行情：同一指数同一报价日一条，避免采样重复加权。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        VOIDED = 'voided', '已作废'

    index = models.ForeignKey(
        PriceIndex, on_delete=models.CASCADE,
        related_name='quotes', verbose_name='价格指数',
    )
    quote_date = models.DateField(verbose_name='报价日期')
    price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='价格')
    source_ref = models.CharField(
        max_length=128, blank=True, default='', verbose_name='来源引用',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.CONFIRMED,
        verbose_name='状态',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_quotes_created', verbose_name='录入人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '指数行情'
        verbose_name_plural = '指数行情'
        ordering = ['-quote_date', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['index', 'quote_date'], name='uniq_trade_quote_index_date',
            ),
        ]

    def __str__(self):
        return f'{self.index.code} {self.quote_date} {self.price}'

    def clean(self):
        if self.price is not None and self.price < 0:
            raise ValidationError({'price': '价格不能为负'})


class TradeContract(DocumentModel):
    """大宗交易合同（对标 BULK_TRADE_SPEC §3.1 TradeContract）：条款唯一事实源。"""

    PricingMode = PricingMixin.PricingMode

    class ContractType(models.TextChoices):
        SPOT = 'spot', '现货'
        LONG_TERM = 'long_term', '年度长协'
        AUCTION = 'auction', '竞拍成交'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        PENDING_APPROVAL = 'pending_approval', '审批中'
        ACTIVE = 'active', '已生效'
        EXECUTING = 'executing', '执行中'
        COMPLETED = 'completed', '已完成'
        CLOSED = 'closed', '已关闭'
        TERMINATED = 'terminated', '已终止'

    class DeliveryMode(models.TextChoices):
        ROAD = 'road', '公路'
        RAIL = 'rail', '铁路'
        WATER = 'water', '水运'
        PICKUP = 'pickup', '客户自提'

    class FreightBearer(models.TextChoices):
        SUPPLIER = 'supplier', '供方承担'
        BUYER = 'buyer', '需方承担'
        PLATFORM = 'platform', '平台承担（结算扣减）'

    # 合同不是会计凭证：完成时不发起补审、不过账；审批由 submit 主动发起。
    doc_type = 'trade_contract'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='合同编号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_contracts', verbose_name='客户',
    )
    contract_type = models.CharField(
        max_length=12, choices=ContractType.choices, default=ContractType.SPOT,
        verbose_name='合同类型',
    )
    sign_date = models.DateField(verbose_name='签订日期')
    valid_from = models.DateField(null=True, blank=True, verbose_name='生效日期')
    valid_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_contracts', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_contracts', verbose_name='计量单位',
    )
    total_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='合同总量',
    )
    tolerance_pct = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='溢短装比例(%)',
    )
    min_order_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='最小提货量',
    )
    order_multiple = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='提货倍数',
    )
    pricing_mode = models.CharField(
        max_length=12, choices=PricingMixin.PricingMode.choices,
        default=PricingMixin.PricingMode.FIXED, verbose_name='定价模式',
    )
    price_index = models.ForeignKey(
        PriceIndex, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='contracts', verbose_name='基准价指数',
    )
    premium = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='升贴水',
    )
    payment_term = models.ForeignKey(
        'finance.PaymentTerm', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_contracts', verbose_name='账期',
    )
    deposit_required = models.BooleanField(default=False, verbose_name='需缴定金')
    deposit_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='定金金额',
    )
    delivery_mode = models.CharField(
        max_length=10, choices=DeliveryMode.choices, default=DeliveryMode.ROAD,
        verbose_name='运输方式',
    )
    freight_bearer = models.CharField(
        max_length=10, choices=FreightBearer.choices, default=FreightBearer.BUYER,
        verbose_name='运费承担方',
    )
    load_place = models.CharField(max_length=128, blank=True, default='', verbose_name='装货地')
    unload_place = models.CharField(max_length=128, blank=True, default='', verbose_name='卸货地')
    quality_standard = models.CharField(
        max_length=64, blank=True, default='', verbose_name='质量标准',
        help_text='T1 记录标准名称；T3 质检模板落地后改为关联',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT,
        verbose_name='合同状态', db_index=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_contracts_owned', verbose_name='负责人',
    )
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='预估金额',
        help_text='按固定价/协议价估算；浮动/暂定价以结算单为准',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_contracts', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_contracts', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_contracts_created', verbose_name='制单人',
    )
    activated_at = models.DateTimeField(null=True, blank=True, verbose_name='生效时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '大宗合同'
        verbose_name_plural = '大宗合同'
        ordering = ['-sign_date', '-id']
        indexes = [models.Index(fields=['doc_status']), models.Index(fields=['status'])]

    def __str__(self):
        return f'{self.doc_no}（{self.partner.name}）'

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    def approval_context(self):
        return {
            'amount': str(self.total_amount),
            'quantity': str(self.total_qty),
            'partner_id': self.partner_id,
        }

    # ---- 统一单据引擎钩子 -------------------------------------------------
    def before_complete(self, operator=None, **ctx):
        if self.status not in (self.Status.ACTIVE, self.Status.EXECUTING):
            raise ValidationError('只有已生效或执行中的合同可以完成')

    def after_complete(self, operator=None, **ctx):
        from django.utils import timezone

        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at', 'updated_at'],
                  using=self._state.db)

    def after_close(self, operator=None, **ctx):
        from django.utils import timezone

        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.save(update_fields=['status', 'closed_at', 'updated_at'],
                  using=self._state.db)

    def after_void(self, operator=None, **ctx):
        if self.status != self.Status.TERMINATED:
            self.status = self.Status.TERMINATED
            self.save(update_fields=['status', 'updated_at'], using=self._state.db)


class TradeContractLine(PricingMixin, models.Model):
    """合同行：SKU × 数量，行级可覆盖合同定价与质量条款。"""

    contract = models.ForeignKey(
        TradeContract, on_delete=models.CASCADE,
        related_name='lines', verbose_name='合同',
    )
    line_no = models.PositiveIntegerField(verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_contract_lines', verbose_name='物料',
    )
    qty = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_contract_lines', verbose_name='单位',
    )
    qty_base = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='基本单位数量',
    )
    fixed_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='固定价',
    )
    quality_standard = models.CharField(
        max_length=64, blank=True, default='', verbose_name='质量标准',
    )
    delivery_period = models.CharField(
        max_length=32, blank=True, default='', verbose_name='交付期',
        help_text='长协月度/批次，如 2026-12',
    )
    tolerance_pct = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True,
        verbose_name='溢短装比例(%)', help_text='留空继承合同',
    )
    min_order_qty = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True,
        verbose_name='最小提货量', help_text='留空继承合同',
    )
    order_multiple = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True,
        verbose_name='提货倍数', help_text='留空继承合同',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='预估金额',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '大宗合同行'
        verbose_name_plural = '大宗合同行'
        ordering = ['line_no', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'line_no'], name='uniq_trade_contract_line_no',
            ),
        ]

    def __str__(self):
        return f'{self.contract.doc_no} 行{self.line_no}'

    def clean(self):
        errors = {}
        if self.qty is not None and self.qty <= 0:
            errors['qty'] = '数量必须大于 0'
        if self.fixed_price is not None and self.fixed_price < 0:
            errors['fixed_price'] = '固定价不能为负'
        if errors:
            raise ValidationError(errors)


class PriceLock(models.Model):
    """锁价记录：锁定后不再随指数变动。行级锁优先于合同级。"""

    contract = models.ForeignKey(
        TradeContract, on_delete=models.CASCADE,
        related_name='price_locks', verbose_name='合同',
    )
    contract_line = models.ForeignKey(
        TradeContractLine, null=True, blank=True, on_delete=models.CASCADE,
        related_name='price_locks', verbose_name='合同行',
    )
    lock_date = models.DateField(verbose_name='锁价日期')
    lock_price = models.DecimalField(
        max_digits=18, decimal_places=6, verbose_name='锁定单价',
    )
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_locks', verbose_name='锁价人',
    )
    reason = models.CharField(max_length=200, blank=True, default='', verbose_name='原因')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '锁价记录'
        verbose_name_plural = '锁价记录'
        ordering = ['-lock_date', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'contract_line', 'lock_date'],
                name='uniq_trade_price_lock_per_day',
            ),
        ]

    def __str__(self):
        return f'{self.contract.doc_no} {self.lock_date} {self.lock_price}'

    def clean(self):
        if self.lock_price is not None and self.lock_price < 0:
            raise ValidationError({'lock_price': '锁定价不能为负'})


class CustomerPriceAgreement(models.Model):
    """一客一价/协议价（Spec §3.1 CustomerPriceAgreement）。"""

    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_price_agreements', verbose_name='客户',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_price_agreements', verbose_name='物料',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_price_agreements', verbose_name='单位',
    )
    price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='协议价')
    min_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='起订量',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_price_agreements', verbose_name='币种',
    )
    valid_from = models.DateField(verbose_name='生效日期')
    valid_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_agreements', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_agreements_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '客户协议价'
        verbose_name_plural = '客户协议价'
        ordering = ['partner_id', 'sku_id', '-valid_from']
        constraints = [
            models.UniqueConstraint(
                fields=['partner', 'sku', 'currency', 'valid_from'],
                name='uniq_trade_agreement_partner_sku_currency_from',
            ),
        ]

    def __str__(self):
        return f'{self.partner.name} {self.sku} {self.price}'

    def clean(self):
        errors = {}
        if self.price is not None and self.price < 0:
            errors['price'] = '协议价不能为负'
        if self.valid_to and self.valid_from and self.valid_to < self.valid_from:
            errors['valid_to'] = '失效日期不能早于生效日期'
        if errors:
            raise ValidationError(errors)


class TradePaymentNode(models.Model):
    """多付款节点（Spec §3.2）：比例/金额 + 触发节点 + 账期天数。"""

    class Trigger(models.TextChoices):
        SIGN = 'sign', '签约'
        BEFORE_DELIVERY = 'before_delivery', '发货前'
        ARRIVAL = 'arrival', '到货'
        ACCEPTANCE = 'acceptance', '验收'
        MONTHLY = 'monthly', '月度'
        AFTER_INVOICE = 'after_invoice', '开票后'

    class Status(models.TextChoices):
        PENDING = 'pending', '待收'
        PAID = 'paid', '已收'
        WAIVED = 'waived', '已免除'

    contract = models.ForeignKey(
        TradeContract, on_delete=models.CASCADE,
        related_name='payment_nodes', verbose_name='合同',
    )
    seq = models.PositiveIntegerField(verbose_name='期次')
    trigger = models.CharField(
        max_length=20, choices=Trigger.choices, default=Trigger.SIGN,
        verbose_name='触发节点',
    )
    ratio = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='比例(%)',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='金额',
    )
    due_days = models.PositiveIntegerField(default=0, verbose_name='账期(天)')
    due_date = models.DateField(null=True, blank=True, verbose_name='到期日')
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态',
    )
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='收款时间')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '付款节点'
        verbose_name_plural = '付款节点'
        ordering = ['contract_id', 'seq']
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'seq'], name='uniq_trade_payment_node_seq',
            ),
        ]

    def __str__(self):
        return f'{self.contract.doc_no} 第{self.seq}期'

    def clean(self):
        errors = {}
        if self.ratio is not None and not (0 <= self.ratio <= 100):
            errors['ratio'] = '比例须在 0–100 之间'
        if self.amount is not None and self.amount < 0:
            errors['amount'] = '金额不能为负'
        if errors:
            raise ValidationError(errors)


class Deposit(models.Model):
    """定金/保证金（Spec §3.2）：可转货款或退还。T3 接 finance.Payment。"""

    class Direction(models.TextChoices):
        RECEIVE = 'receive', '收取'
        PAY = 'pay', '支付'

    class Status(models.TextChoices):
        PENDING = 'pending', '待收付'
        RECEIVED = 'received', '已收付'
        APPLIED = 'applied', '已转货款'
        REFUNDED = 'refunded', '已退还'
        WAIVED = 'waived', '已免除'

    contract = models.ForeignKey(
        TradeContract, on_delete=models.CASCADE,
        related_name='deposits', verbose_name='合同',
    )
    direction = models.CharField(
        max_length=10, choices=Direction.choices, default=Direction.RECEIVE,
        verbose_name='方向',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='金额')
    due_date = models.DateField(null=True, blank=True, verbose_name='约定日期')
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态',
    )
    payment = models.ForeignKey(
        'finance.Payment', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_deposits', verbose_name='收付款单',
    )
    received_at = models.DateTimeField(null=True, blank=True, verbose_name='收付时间')
    applied_at = models.DateTimeField(null=True, blank=True, verbose_name='转货款时间')
    refunded_at = models.DateTimeField(null=True, blank=True, verbose_name='退还时间')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '定金/保证金'
        verbose_name_plural = '定金/保证金'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.contract.doc_no} {self.get_direction_display()} {self.amount}'

    def clean(self):
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': '金额必须大于 0'})


class CreditLimit(models.Model):
    """客户授信额度（Spec §3.2）：合同生效前校验可用额度。"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '启用'
        SUSPENDED = 'suspended', '暂停'

    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_credit_limits', verbose_name='客户',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_credit_limits', verbose_name='币种',
    )
    limit_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='授信额度',
    )
    used_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='已用额度',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE,
        verbose_name='状态',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_credit_limits', verbose_name='所属组织',
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_credit_limits_updated', verbose_name='更新人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '客户授信'
        verbose_name_plural = '客户授信'
        ordering = ['partner_id', 'currency_id']
        constraints = [
            models.UniqueConstraint(
                fields=['partner', 'currency'], name='uniq_trade_credit_partner_currency',
            ),
        ]

    def __str__(self):
        return f'{self.partner.name} {self.limit_amount}'

    @property
    def available_amount(self):
        return (self.limit_amount or Decimal('0')) - (self.used_amount or Decimal('0'))

    def clean(self):
        errors = {}
        if self.limit_amount is not None and self.limit_amount < 0:
            errors['limit_amount'] = '授信额度不能为负'
        if self.used_amount is not None and self.used_amount < 0:
            errors['used_amount'] = '已用额度不能为负'
        if errors:
            raise ValidationError(errors)


# ---------------------------------------------------------------------------
# M6-2 T2 交付与物流（Spec §3.3）：提货计划/提货单、车辆/司机、派车、地磅、磅单
# ---------------------------------------------------------------------------


class DeliveryPlan(models.Model):
    """长协月度/批次提货计划（Spec §3.3 DeliveryPlan）：planned→confirmed→executing→completed。"""

    class Status(models.TextChoices):
        PLANNED = 'planned', '已计划'
        CONFIRMED = 'confirmed', '已确认'
        EXECUTING = 'executing', '执行中'
        COMPLETED = 'completed', '已完成'
        CANCELLED = 'cancelled', '已取消'

    contract = models.ForeignKey(
        TradeContract, on_delete=models.CASCADE,
        related_name='delivery_plans', verbose_name='合同',
    )
    period = models.CharField(
        max_length=32, verbose_name='计划期',
        help_text='月度/批次标识，如 2026-12、2026-12-W1',
    )
    planned_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='计划数量',
        help_text='按合同计量单位',
    )
    planned_date = models.DateField(verbose_name='计划提货日期')
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PLANNED,
        verbose_name='状态', db_index=True,
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_plans', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_plans', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_plans_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '提货计划'
        verbose_name_plural = '提货计划'
        ordering = ['planned_date', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'period'], name='uniq_trade_delivery_plan_period',
            ),
        ]

    def __str__(self):
        return f'{self.contract.doc_no} {self.period}'

    def clean(self):
        if self.planned_qty is not None and self.planned_qty <= 0:
            raise ValidationError({'planned_qty': '计划数量必须大于 0'})


class DeliveryOrder(DocumentModel):
    """提货/发货执行单（Spec §3.3 DeliveryOrder，TD）：完成后驱动 warehouse.InOut。"""

    class Status(models.TextChoices):
        PLANNED = 'planned', '已计划'
        DISPATCHED = 'dispatched', '已派车'
        WEIGHING_IN = 'weighing_in', '进场过磅'
        LOADING = 'loading', '装货中'
        WEIGHING_OUT = 'weighing_out', '出场过磅'
        SIGNED = 'signed', '已签收'
        SETTLED = 'settled', '已结算'
        CLOSED = 'closed', '已关闭'
        CANCELLED = 'cancelled', '已取消'

    # 提货单不做会计过账；doc_type 供统一引擎/审计识别。
    doc_type = 'trade_delivery'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='提货单号')
    doc_date = models.DateField(verbose_name='业务日期')
    contract = models.ForeignKey(
        TradeContract, on_delete=models.PROTECT,
        related_name='delivery_orders', verbose_name='合同',
    )
    plan = models.ForeignKey(
        DeliveryPlan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='delivery_orders', verbose_name='提货计划',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_delivery_orders', verbose_name='客户',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='trade_delivery_orders', verbose_name='发货仓库',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_delivery_orders', verbose_name='物料',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_delivery_orders', verbose_name='计量单位',
    )
    planned_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='计划数量',
    )
    planned_qty_base = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='计划基本单位数量',
    )
    actual_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='实提数量',
        help_text='以磅单净重为准，按本单计量单位',
    )
    qty_base = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='基本单位数量',
    )
    transport_mode = models.CharField(
        max_length=10, choices=TradeContract.DeliveryMode.choices,
        default=TradeContract.DeliveryMode.ROAD, verbose_name='运输方式',
    )
    load_place = models.CharField(max_length=128, blank=True, default='', verbose_name='装货地')
    unload_place = models.CharField(max_length=128, blank=True, default='', verbose_name='卸货地')
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PLANNED,
        verbose_name='状态', db_index=True,
    )
    dispatched_at = models.DateTimeField(null=True, blank=True, verbose_name='派车时间')
    signed_at = models.DateTimeField(null=True, blank=True, verbose_name='签收时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_orders', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_delivery_orders_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '提货单'
        verbose_name_plural = '提货单'
        ordering = ['-doc_date', '-id']
        indexes = [
            models.Index(fields=['doc_status']),
            models.Index(fields=['status']),
            models.Index(fields=['contract']),
        ]

    def __str__(self):
        return f'{self.doc_no}（{self.partner.name}）'

    @property
    def is_editable(self):
        return self.status == self.Status.PLANNED

    def before_complete(self, operator=None, **ctx):
        ticket = self.weigh_tickets.filter(
            status=WeighTicket.Status.WEIGHED_OUT,
        ).order_by('-id').first()
        if ticket is None:
            raise ValidationError('请先完成出场过磅（毛重/皮重齐全）再签收')
        if self.actual_qty is None or self.actual_qty <= 0:
            raise ValidationError('实提数量必须大于 0')
        if self.qty_base != self.qty_base.to_integral_value():
            raise ValidationError(
                f'基本单位数量必须为整数才能出入库（当前 {self.qty_base}）'
            )

    def after_complete(self, operator=None, **ctx):
        from django.utils import timezone

        from . import services

        services.issue_delivery_stock(self, operator=operator)
        self.status = self.Status.SIGNED
        self.signed_at = timezone.now()
        self.save(update_fields=['status', 'signed_at', 'updated_at'])

    def after_close(self, operator=None, **ctx):
        from django.utils import timezone

        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.save(update_fields=['status', 'closed_at', 'updated_at'])

    def after_void(self, operator=None, **ctx):
        if self.status != self.Status.CANCELLED:
            self.status = self.Status.CANCELLED
            self.save(update_fields=['status', 'updated_at'])
        self.transport_orders.exclude(
            status=TransportOrder.Status.CANCELLED,
        ).update(status=TransportOrder.Status.CANCELLED)
        self.weigh_tickets.exclude(status=WeighTicket.Status.VOIDED).update(
            status=WeighTicket.Status.VOIDED,
        )


class Vehicle(models.Model):
    """车辆档案（Spec §3.3 Vehicle）：按承运商维护，车牌全局唯一。"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '启用'
        INACTIVE = 'inactive', '停用'

    carrier = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_vehicles', verbose_name='承运商',
    )
    plate_no = models.CharField(max_length=16, unique=True, verbose_name='车牌号')
    vehicle_type = models.CharField(
        max_length=32, blank=True, default='', verbose_name='车型',
        help_text='自卸车/厢式车/罐车/平板等',
    )
    max_load = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='核定载重',
        help_text='按商品计量单位，0 表示不限',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE,
        verbose_name='状态',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_vehicles', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_vehicles_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '车辆'
        verbose_name_plural = '车辆'
        ordering = ['plate_no']

    def __str__(self):
        return f'{self.plate_no}（{self.carrier.name}）'

    def clean(self):
        if not (self.plate_no or '').strip():
            raise ValidationError({'plate_no': '车牌号不能为空'})
        if self.max_load is not None and self.max_load < 0:
            raise ValidationError({'max_load': '核定载重不能为负'})


class Driver(models.Model):
    """司机档案（Spec §3.3 Driver）：证件号脱敏存储。"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '启用'
        INACTIVE = 'inactive', '停用'

    carrier = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_drivers', verbose_name='承运商',
    )
    name = models.CharField(max_length=32, verbose_name='姓名')
    phone = models.CharField(max_length=20, blank=True, default='', verbose_name='电话')
    id_no_masked = models.CharField(
        max_length=32, blank=True, default='', verbose_name='证件号（脱敏）',
        help_text='只存脱敏后的证件号，如 110***********1234',
    )
    license_no = models.CharField(
        max_length=32, blank=True, default='', verbose_name='驾驶证号',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE,
        verbose_name='状态',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_drivers', verbose_name='所属组织',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '司机'
        verbose_name_plural = '司机'
        ordering = ['carrier_id', 'name']

    def __str__(self):
        return f'{self.name}（{self.carrier.name}）'

    def clean(self):
        if not (self.name or '').strip():
            raise ValidationError({'name': '司机姓名不能为空'})


class TransportOrder(DocumentModel):
    """派车单（Spec §3.3 TransportOrder，TO）：dispatched→loaded→in_transit→delivered→settled。"""

    class Status(models.TextChoices):
        DISPATCHED = 'dispatched', '已派车'
        LOADED = 'loaded', '已装货'
        IN_TRANSIT = 'in_transit', '在途'
        DELIVERED = 'delivered', '已送达'
        SETTLED = 'settled', '已结算'
        CANCELLED = 'cancelled', '已取消'

    doc_type = 'trade_transport'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='派车单号')
    delivery_order = models.ForeignKey(
        DeliveryOrder, on_delete=models.PROTECT,
        related_name='transport_orders', verbose_name='提货单',
    )
    carrier = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_transport_orders', verbose_name='承运商',
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT,
        related_name='transport_orders', verbose_name='车辆',
    )
    driver = models.ForeignKey(
        Driver, on_delete=models.PROTECT,
        related_name='transport_orders', verbose_name='司机',
    )
    freight_bearer = models.CharField(
        max_length=10, choices=TradeContract.FreightBearer.choices,
        default=TradeContract.FreightBearer.BUYER, verbose_name='运费承担方',
    )
    freight_rate = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='运费单价',
        help_text='按提货单计量单位计',
    )
    freight_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='运费金额',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DISPATCHED,
        verbose_name='状态', db_index=True,
    )
    dispatched_at = models.DateTimeField(null=True, blank=True, verbose_name='派车时间')
    delivered_at = models.DateTimeField(null=True, blank=True, verbose_name='送达时间')
    settled_at = models.DateTimeField(null=True, blank=True, verbose_name='结算时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_transport_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_transport_orders', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_transport_orders_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '派车单'
        verbose_name_plural = '派车单'
        ordering = ['-id']

    def __str__(self):
        return f'{self.doc_no} {self.vehicle.plate_no}'

    def clean(self):
        if self.freight_rate is not None and self.freight_rate < 0:
            raise ValidationError({'freight_rate': '运费单价不能为负'})


class WeighbridgeDevice(models.Model):
    """地磅设备注册（Spec §3.4 WeighbridgeDevice）：协议只作适配器键，不写设备细节。"""

    class Protocol(models.TextChoices):
        SERIAL = 'serial', '串口'
        TCP = 'tcp', 'TCP'
        HTTP = 'http', 'HTTP 中间件'
        SDK = 'sdk', '厂商 SDK'

    code = models.CharField(max_length=32, unique=True, verbose_name='设备编码')
    name = models.CharField(max_length=64, verbose_name='设备名称')
    protocol = models.CharField(
        max_length=10, choices=Protocol.choices, default=Protocol.HTTP,
        verbose_name='接入协议',
    )
    endpoint = models.CharField(
        max_length=200, blank=True, default='', verbose_name='连接地址',
        help_text='串口名/TCP 地址/HTTP 回调地址，按协议解释',
    )
    adapter_code = models.CharField(
        max_length=32, blank=True, default='default', verbose_name='适配器编码',
        help_text='common_doc.integrations 注册表中的地磅适配器键',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_weighbridge_devices', verbose_name='所属仓库',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_weighbridge_devices', verbose_name='所属组织',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '地磅设备'
        verbose_name_plural = '地磅设备'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class WeighTicket(models.Model):
    """磅单（Spec §3.4 WeighTicket，WT）：净重 = 毛重 − 皮重，以净重结算。"""

    class Source(models.TextChoices):
        DEVICE = 'device', '设备采集'
        MANUAL = 'manual', '人工补录'

    class Status(models.TextChoices):
        PENDING = 'pending', '待称重'
        WEIGHED_IN = 'weighed_in', '已进场地磅'
        WEIGHED_OUT = 'weighed_out', '已出场过磅'
        CONFIRMED = 'confirmed', '已确认'
        VOIDED = 'voided', '已作废'

    ticket_no = models.CharField(max_length=32, unique=True, verbose_name='磅单号')
    delivery_order = models.ForeignKey(
        DeliveryOrder, on_delete=models.PROTECT,
        related_name='weigh_tickets', verbose_name='提货单',
    )
    device = models.ForeignKey(
        WeighbridgeDevice, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='weigh_tickets', verbose_name='地磅设备',
    )
    plate_no = models.CharField(max_length=16, blank=True, default='', verbose_name='车牌号')
    gross_weight = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, verbose_name='毛重',
    )
    tare_weight = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, verbose_name='皮重',
    )
    net_weight = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='净重',
    )
    weigh_in_at = models.DateTimeField(null=True, blank=True, verbose_name='进场时间')
    weigh_out_at = models.DateTimeField(null=True, blank=True, verbose_name='出场时间')
    photos = models.JSONField(default=list, blank=True, verbose_name='照片')
    source = models.CharField(
        max_length=10, choices=Source.choices, default=Source.MANUAL,
        verbose_name='来源',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态', db_index=True,
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_weigh_tickets', verbose_name='操作人',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '磅单'
        verbose_name_plural = '磅单'
        ordering = ['-id']

    def __str__(self):
        return f'{self.ticket_no} {self.net_weight}'

    def clean(self):
        errors = {}
        if self.gross_weight is not None and self.gross_weight < 0:
            errors['gross_weight'] = '毛重不能为负'
        if self.tare_weight is not None and self.tare_weight < 0:
            errors['tare_weight'] = '皮重不能为负'
        if (self.gross_weight is not None and self.tare_weight is not None
                and self.tare_weight > self.gross_weight):
            errors['tare_weight'] = '皮重不能大于毛重'
        if errors:
            raise ValidationError(errors)


# 业务状态 → 统一单据七态的同步表（供服务层使用）
STATUS_DOC_STATUS = {
    TradeContract.Status.DRAFT: DocStatus.DRAFTED,
    TradeContract.Status.PENDING_APPROVAL: DocStatus.IN_PROGRESS,
    TradeContract.Status.ACTIVE: DocStatus.IN_PROGRESS,
    TradeContract.Status.EXECUTING: DocStatus.IN_PROGRESS,
    TradeContract.Status.COMPLETED: DocStatus.COMPLETED,
    TradeContract.Status.CLOSED: DocStatus.CLOSED,
    TradeContract.Status.TERMINATED: DocStatus.VOIDED,
}

# 提货单业务状态 → 统一七态：签收为 CO，关闭为 CL，取消为 VO。
DELIVERY_DOC_STATUS = {
    DeliveryOrder.Status.PLANNED: DocStatus.DRAFTED,
    DeliveryOrder.Status.DISPATCHED: DocStatus.IN_PROGRESS,
    DeliveryOrder.Status.WEIGHING_IN: DocStatus.IN_PROGRESS,
    DeliveryOrder.Status.LOADING: DocStatus.IN_PROGRESS,
    DeliveryOrder.Status.WEIGHING_OUT: DocStatus.IN_PROGRESS,
    DeliveryOrder.Status.SIGNED: DocStatus.COMPLETED,
    DeliveryOrder.Status.SETTLED: DocStatus.COMPLETED,
    DeliveryOrder.Status.CLOSED: DocStatus.CLOSED,
    DeliveryOrder.Status.CANCELLED: DocStatus.VOIDED,
}

# 派车单状态 → 统一七态：送达/结算为 CO，取消为 VO，其余处理中。
TRANSPORT_DOC_STATUS = {
    TransportOrder.Status.DISPATCHED: DocStatus.IN_PROGRESS,
    TransportOrder.Status.LOADED: DocStatus.IN_PROGRESS,
    TransportOrder.Status.IN_TRANSIT: DocStatus.IN_PROGRESS,
    TransportOrder.Status.DELIVERED: DocStatus.COMPLETED,
    TransportOrder.Status.SETTLED: DocStatus.COMPLETED,
    TransportOrder.Status.CANCELLED: DocStatus.VOIDED,
}