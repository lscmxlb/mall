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

    class SamplingBasis(models.TextChoices):
        NATURAL = 'natural', '自然日'
        WORKDAY = 'workday', '工作日'
        DELIVERY = 'delivery', '提货日'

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
    sampling_basis = models.CharField(
        max_length=10, choices=SamplingBasis.choices,
        default=SamplingBasis.NATURAL, verbose_name='指数采样口径',
        help_text='自然日=窗口内全部已确认行情；工作日=仅周一至周五；提货日=仅提货日行情',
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
        # 磅单确认只是"读数锁定"，签收是客户收货；两者是独立动作，
        # 出场过磅后无论磅单是待确认还是已确认，均允许签收。
        ticket = self.weigh_tickets.filter(
            status__in=(
                WeighTicket.Status.WEIGHED_OUT,
                WeighTicket.Status.CONFIRMED,
            ),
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


class QualityStandard(models.Model):
    """质检指标模板（Spec §3.4 QualityStandard，QC 模板）：指标与奖罚规则 JSON 化。"""

    objects = scoped_manager('created_by', None, 'org')

    name = models.CharField(max_length=64, verbose_name='模板名称')
    version = models.CharField(max_length=16, default='1.0', verbose_name='版本')
    sku = models.ForeignKey(
        'products.Sku', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_standards', verbose_name='适用物料',
    )
    category = models.ForeignKey(
        'content.Category', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_standards', verbose_name='适用分类',
    )
    indicators = models.JSONField(
        default=list, blank=True, verbose_name='指标配置',
        help_text='[{code,name,unit,min,max,target,direction(higher/lower),'
                  'penalty_rate,bonus_rate}]，奖罚率为百分比',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_standards', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_standards_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '质检标准'
        verbose_name_plural = '质检标准'
        ordering = ['name', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'version'], name='uniq_trade_quality_standard_version',
            ),
        ]

    def __str__(self):
        return f'{self.name} v{self.version}'


class QualityInspection(models.Model):
    """化验/质检单（Spec §3.4 QualityInspection）：结论与质量调整额直接进结算。"""

    class Conclusion(models.TextChoices):
        PASS = 'pass', '合格'
        DOWNGRADE = 'downgrade', '降级'
        REJECT = 'reject', '拒收'

    class Status(models.TextChoices):
        PENDING = 'pending', '待取样'
        SAMPLED = 'sampled', '已取样'
        TESTING = 'testing', '化验中'
        CONFIRMED = 'confirmed', '已确认'
        REJECTED = 'rejected', '已拒收'

    doc_type = 'trade_quality'

    objects = scoped_manager('created_by', 'department', 'org')

    inspection_no = models.CharField(max_length=32, unique=True, verbose_name='质检单号')
    delivery_order = models.ForeignKey(
        DeliveryOrder, on_delete=models.PROTECT,
        related_name='quality_inspections', verbose_name='提货单',
    )
    standard = models.ForeignKey(
        QualityStandard, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inspections', verbose_name='质检标准',
    )
    sample_no = models.CharField(max_length=32, blank=True, default='', verbose_name='样品号')
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_inspections', verbose_name='化验员',
    )
    inspected_at = models.DateTimeField(null=True, blank=True, verbose_name='化验时间')
    results = models.JSONField(
        default=list, blank=True, verbose_name='化验结果',
        help_text='[{code,name,value}]，指标编码对应质检标准 indicators',
    )
    conclusion = models.CharField(
        max_length=12, choices=Conclusion.choices, default=Conclusion.PASS,
        verbose_name='结论',
    )
    adjust_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='质量调整额',
        help_text='正数加价、负数扣罚，由服务层按标准与结算数量计算',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态', db_index=True,
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_inspections', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_inspections', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_quality_inspections_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '质检单'
        verbose_name_plural = '质检单'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['delivery_order']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f'{self.inspection_no}（{self.get_conclusion_display()}）'


class Settlement(DocumentModel):
    """大宗结算单（Spec §3.5 Settlement，TS）：实提量结算，开票驱动应收。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        INVOICED = 'invoiced', '已开票'
        RECEIVED = 'received', '已收款'
        CLOSED = 'closed', '已关闭'
        VOIDED = 'voided', '已作废'

    doc_type = 'trade_settlement'

    objects = scoped_manager('created_by', 'department', 'org')

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.CONFIRMED: DocStatus.IN_PROGRESS,
        Status.INVOICED: DocStatus.COMPLETED,
        Status.RECEIVED: DocStatus.COMPLETED,
        Status.CLOSED: DocStatus.CLOSED,
        Status.VOIDED: DocStatus.VOIDED,
    }

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='结算单号')
    doc_date = models.DateField(verbose_name='结算日期')
    contract = models.ForeignKey(
        TradeContract, on_delete=models.PROTECT,
        related_name='settlements', verbose_name='合同',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_settlements', verbose_name='客户',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_settlements', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_settlements', verbose_name='计量单位',
    )
    period = models.CharField(
        max_length=32, blank=True, default='', verbose_name='结算期',
        help_text='如 2026-12；同合同同期不重复',
    )
    qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='结算数量',
    )
    avg_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='结算均价',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='货款金额',
    )
    quality_adjust = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='质量调整',
    )
    freight_adjust = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='运费调整',
        help_text='需方承担为正（加收），平台承担为负（扣减）',
    )
    other_adjust = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='其他调整',
    )
    final_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='结算金额',
    )
    over_tolerance = models.BooleanField(default=False, verbose_name='超溢短装')
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT,
        verbose_name='状态', db_index=True,
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_settlements', verbose_name='销售发票',
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    invoiced_at = models.DateTimeField(null=True, blank=True, verbose_name='开票时间')
    received_at = models.DateTimeField(null=True, blank=True, verbose_name='收款时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_settlements', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_settlements', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_settlements_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '大宗结算单'
        verbose_name_plural = '大宗结算单'
        ordering = ['-doc_date', '-id']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['contract']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'period'],
                condition=~models.Q(status='voided'),
                name='uniq_trade_settlement_contract_period',
            ),
        ]

    def __str__(self):
        return f'{self.doc_no}（{self.partner.name}）'

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    @property
    def freight_deduction(self):
        return max(Decimal('0'), -Decimal(self.freight_adjust or 0))

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        self.doc_status = self.DOC_STATUS_MAP.get(self.status, DocStatus.DRAFTED)
        if update_fields is not None and 'status' in update_fields \
                and 'doc_status' not in update_fields:
            update_fields = list(update_fields) + ['doc_status']
        return super().save(
            force_insert=force_insert, force_update=force_update,
            using=using, update_fields=update_fields,
        )


class SettlementLine(models.Model):
    """结算明细（Spec §3.5 SettlementLine）：按提货单/磅单追溯数量与单价。"""

    settlement = models.ForeignKey(
        Settlement, on_delete=models.CASCADE,
        related_name='lines', verbose_name='结算单',
    )
    line_no = models.PositiveIntegerField(verbose_name='行号')
    delivery_order = models.ForeignKey(
        DeliveryOrder, on_delete=models.PROTECT,
        related_name='settlement_lines', verbose_name='提货单',
    )
    weigh_ticket = models.ForeignKey(
        WeighTicket, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='settlement_lines', verbose_name='磅单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_settlement_lines', verbose_name='物料',
    )
    qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='结算数量',
    )
    price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='结算单价',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='金额',
    )
    quality_adjust = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='质量调整',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')

    class Meta:
        verbose_name = '结算明细'
        verbose_name_plural = '结算明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.settlement.doc_no}-{self.line_no}'


class FreightSettlement(models.Model):
    """承运商运费结算（Spec §3.3 FreightSettlement，FS）：确认后生成应付。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        PAID = 'paid', '已支付'
        VOIDED = 'voided', '已作废'

    objects = scoped_manager('created_by', 'department', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='运费结算单号')
    doc_date = models.DateField(verbose_name='结算日期')
    carrier = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_freight_settlements', verbose_name='承运商',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_freight_settlements', verbose_name='币种',
    )
    period = models.CharField(max_length=32, blank=True, default='', verbose_name='结算期')
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='运费金额（含税）',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=9, verbose_name='税率（%）',
        help_text='运输服务增值税率，默认 9%',
    )
    is_tax_inclusive = models.BooleanField(
        default=True, verbose_name='派车运费含税',
        help_text='勾选表示派车单运费为含税价，确认时拆分不含税金额与进项税额',
    )
    net_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='不含税运费',
    )
    tax_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='进项税额',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
        help_text='结算币种 → 本位币；本位币固定为 1',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT,
        verbose_name='状态', db_index=True,
    )
    payable = models.ForeignKey(
        'finance.Payable', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_freight_settlements', verbose_name='应付单',
    )
    journal = models.ForeignKey(
        'accounting.Journal', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_freight_settlements', verbose_name='运费凭证',
    )
    carrier_invoice_no = models.CharField(
        max_length=64, blank=True, default='', verbose_name='承运商发票号',
    )
    invoice_received_at = models.DateTimeField(
        null=True, blank=True, verbose_name='收票时间',
    )
    transport_orders = models.ManyToManyField(
        TransportOrder, related_name='freight_settlements', verbose_name='派车单',
        blank=True,
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='支付时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_freight_settlements', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_freight_settlements', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_freight_settlements_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '运费结算'
        verbose_name_plural = '运费结算'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['carrier', 'period'],
                condition=~models.Q(status='voided'),
                name='uniq_trade_freight_carrier_period',
            ),
        ]

    def __str__(self):
        return f'{self.doc_no}（{self.carrier.name}）'


# ---------------------------------------------------------------------------
# T4 竞拍（BULK_TRADE_SPEC §3.6）
# ---------------------------------------------------------------------------


class Auction(models.Model):
    """竞拍场次（Spec §3.6 Auction）：英式增价或密封报价，成交转合同。"""

    class Mode(models.TextChoices):
        ENGLISH = 'english', '英式增价'
        SEALED = 'sealed', '密封报价'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        PUBLISHED = 'published', '已发布'
        BIDDING = 'bidding', '竞价中'
        CLOSED = 'closed', '已截标'
        AWARDED = 'awarded', '已授标'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=32, unique=True, verbose_name='场次编号')
    title = models.CharField(max_length=128, verbose_name='场次名称')
    mode = models.CharField(
        max_length=10, choices=Mode.choices, default=Mode.ENGLISH, verbose_name='竞价方式',
    )
    start_at = models.DateTimeField(verbose_name='开始时间')
    end_at = models.DateTimeField(verbose_name='截止时间')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_auctions', verbose_name='币种',
    )
    deposit_ratio = models.DecimalField(
        max_digits=7, decimal_places=4, default=10, verbose_name='保证金比例(%)',
        help_text='按标的估值（数量×起拍价）计收，可被标的自定义金额覆盖',
    )
    extension_window_minutes = models.PositiveIntegerField(
        default=3, verbose_name='延时触发窗口(分钟)',
        help_text='英式竞价：截止前该窗口内出现新报价则顺延',
    )
    extension_minutes = models.PositiveIntegerField(
        default=3, verbose_name='顺延时长(分钟)',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT,
        verbose_name='状态', db_index=True,
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auctions', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auctions', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auctions_created', verbose_name='创建人',
    )
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='发布时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='截标时间')
    awarded_at = models.DateTimeField(null=True, blank=True, verbose_name='授标时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '竞拍场次'
        verbose_name_plural = '竞拍场次'
        ordering = ['-start_at', '-id']
        indexes = [models.Index(fields=['status'])]

    def __str__(self):
        return f'{self.code}（{self.title}）'

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    @property
    def is_biddable(self):
        return self.status in (self.Status.PUBLISHED, self.Status.BIDDING)


class AuctionLot(models.Model):
    """竞拍标的（Spec §3.6 AuctionLot）：一个 SKU × 整标数量。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '竞价中'
        SOLD = 'sold', '已成交'
        UNSOLD = 'unsold', '流拍'
        CANCELLED = 'cancelled', '已取消'

    auction = models.ForeignKey(
        Auction, on_delete=models.CASCADE,
        related_name='lots', verbose_name='竞拍场次',
    )
    line_no = models.PositiveIntegerField(verbose_name='标的序号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_auction_lots', verbose_name='物料',
    )
    qty = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_auction_lots', verbose_name='单位',
    )
    qty_base = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='基本单位数量',
    )
    start_price = models.DecimalField(
        max_digits=18, decimal_places=6, verbose_name='起拍价',
    )
    min_increment = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='最小加价幅度',
    )
    buy_now_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='一口价',
        help_text='0 表示不设一口价',
    )
    reserve_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='保留价',
        help_text='最高报价低于保留价则流拍；0 表示不设保留价',
    )
    deposit_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='保证金金额',
        help_text='留空按场次比例自动计算（数量×起拍价×比例）',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT,
        verbose_name='状态', db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '竞拍标的'
        verbose_name_plural = '竞拍标的'
        ordering = ['line_no', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['auction', 'line_no'], name='uniq_trade_auction_lot_no',
            ),
        ]

    def __str__(self):
        return f'{self.auction.code}-{self.line_no:02d}'

    def clean(self):
        errors = {}
        if self.qty is not None and self.qty <= 0:
            errors['qty'] = '数量必须大于 0'
        if self.start_price is not None and self.start_price < 0:
            errors['start_price'] = '起拍价不能为负'
        if self.min_increment is not None and self.min_increment < 0:
            errors['min_increment'] = '最小加价幅度不能为负'
        if (self.buy_now_price and self.start_price
                and self.buy_now_price < self.start_price):
            errors['buy_now_price'] = '一口价不能低于起拍价'
        if (self.reserve_price and self.start_price
                and self.reserve_price < self.start_price):
            errors['reserve_price'] = '保留价不能低于起拍价'
        if errors:
            raise ValidationError(errors)


class AuctionDeposit(models.Model):
    """竞拍保证金（Spec §2.3）：按标的估值比例缴纳，可退还/没收/转定金。"""

    class Status(models.TextChoices):
        PENDING = 'pending', '待缴纳'
        PAID = 'paid', '已缴纳'
        REFUNDED = 'refunded', '已退还'
        FORFEITED = 'forfeited', '已没收'
        CONVERTED = 'converted', '已转定金'

    auction = models.ForeignKey(
        Auction, on_delete=models.CASCADE,
        related_name='auction_deposits', verbose_name='竞拍场次',
    )
    lot = models.ForeignKey(
        AuctionLot, on_delete=models.CASCADE,
        related_name='deposits', verbose_name='竞拍标的',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_auction_deposits', verbose_name='客户',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='金额')
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态', db_index=True,
    )
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='缴纳时间')
    refunded_at = models.DateTimeField(null=True, blank=True, verbose_name='退还时间')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auction_deposits_created', verbose_name='登记人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '竞拍保证金'
        verbose_name_plural = '竞拍保证金'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['lot', 'partner'], name='uniq_trade_auction_deposit',
            ),
        ]

    def __str__(self):
        return f'{self.lot} {self.partner.name} {self.amount}'

    def clean(self):
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': '保证金金额必须大于 0'})


class AuctionBid(models.Model):
    """出价（Spec §3.6 AuctionBid）：英式逐次加价，密封仅一次暗标。"""

    class Status(models.TextChoices):
        VALID = 'valid', '有效'
        OUTBID = 'outbid', '已被超过'
        WON = 'won', '已中标'
        LOST = 'lost', '未中标'
        WITHDRAWN = 'withdrawn', '已撤回'

    lot = models.ForeignKey(
        AuctionLot, on_delete=models.CASCADE,
        related_name='bids', verbose_name='竞拍标的',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_auction_bids', verbose_name='客户',
    )
    price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='报价')
    qty = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    deposit = models.ForeignKey(
        AuctionDeposit, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='bids', verbose_name='保证金',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.VALID,
        verbose_name='状态', db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auction_bids_created', verbose_name='报价人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '竞拍出价'
        verbose_name_plural = '竞拍出价'
        ordering = ['-price', 'created_at', 'id']
        indexes = [models.Index(fields=['lot', 'status'])]

    def __str__(self):
        return f'{self.lot} {self.partner.name} {self.price}'

    def clean(self):
        errors = {}
        if self.price is not None and self.price <= 0:
            errors['price'] = '报价必须大于 0'
        if self.qty is not None and self.qty <= 0:
            errors['qty'] = '报价数量必须大于 0'
        if errors:
            raise ValidationError(errors)


class AuctionResult(models.Model):
    """成交结果（Spec §3.6 AuctionResult）：授标后生成竞拍成交合同。"""

    class Status(models.TextChoices):
        PENDING = 'pending', '待授标'
        AWARDED = 'awarded', '已授标'
        FORFEITED = 'forfeited', '已违约'
        CANCELLED = 'cancelled', '已取消'

    lot = models.OneToOneField(
        AuctionLot, on_delete=models.CASCADE,
        related_name='result', verbose_name='竞拍标的',
    )
    winner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_auction_wins', verbose_name='中标客户',
    )
    deal_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='成交价')
    deal_qty = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='成交数量')
    contract = models.ForeignKey(
        TradeContract, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='auction_results', verbose_name='成交合同',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING,
        verbose_name='状态', db_index=True,
    )
    awarded_at = models.DateTimeField(null=True, blank=True, verbose_name='授标时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_auction_results_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '竞拍结果'
        verbose_name_plural = '竞拍结果'
        ordering = ['-id']

    def __str__(self):
        return f'{self.lot} → {self.winner.name}'


class PriceAdjustment(DocumentModel):
    """暂定价补差单（Spec §5.2 pending，PA）：结算后指数发布，按差价补开发票。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        INVOICED = 'invoiced', '已开票'
        CLOSED = 'closed', '已关闭'
        VOIDED = 'voided', '已作废'

    doc_type = 'trade_adjustment'

    objects = scoped_manager('created_by', 'department', 'org')

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.CONFIRMED: DocStatus.IN_PROGRESS,
        Status.INVOICED: DocStatus.COMPLETED,
        Status.CLOSED: DocStatus.CLOSED,
        Status.VOIDED: DocStatus.VOIDED,
    }

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='补差单号')
    doc_date = models.DateField(verbose_name='业务日期')
    contract = models.ForeignKey(
        TradeContract, on_delete=models.PROTECT,
        related_name='price_adjustments', verbose_name='合同',
    )
    settlement = models.ForeignKey(
        'trade.Settlement', on_delete=models.PROTECT,
        related_name='price_adjustments', verbose_name='原结算单',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='trade_price_adjustments', verbose_name='客户',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='trade_price_adjustments', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', on_delete=models.PROTECT,
        related_name='trade_price_adjustments', verbose_name='计量单位',
    )
    price_index = models.ForeignKey(
        PriceIndex, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='price_adjustments', verbose_name='基准价指数',
    )
    period = models.CharField(max_length=32, blank=True, default='', verbose_name='结算期')
    window_start = models.DateField(null=True, blank=True, verbose_name='采样开始日')
    window_end = models.DateField(null=True, blank=True, verbose_name='采样结束日')
    qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='补差数量',
    )
    provisional_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='暂定均价',
    )
    final_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='最终均价',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='补差金额',
        help_text='正数补收、负数冲减；含质量奖罚随单价变动部分',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT,
        verbose_name='状态', db_index=True,
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_adjustments', verbose_name='补差/红字发票',
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    invoiced_at = models.DateTimeField(null=True, blank=True, verbose_name='开票时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_adjustments', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_adjustments', verbose_name='所属部门',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='trade_price_adjustments_created', verbose_name='制单人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '价格补差单'
        verbose_name_plural = '价格补差单'
        ordering = ['-doc_date', '-id']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['contract']),
            models.Index(fields=['settlement']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['settlement'],
                condition=~models.Q(status='voided'),
                name='uniq_trade_adjustment_settlement',
            ),
        ]

    def __str__(self):
        return f'{self.doc_no}（{self.period or self.doc_date}）'

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        self.doc_status = self.DOC_STATUS_MAP.get(self.status, DocStatus.DRAFTED)
        if update_fields is not None and 'status' in update_fields \
                and 'doc_status' not in update_fields:
            update_fields = list(update_fields) + ['doc_status']
        return super().save(
            force_insert=force_insert, force_update=force_update,
            using=using, update_fields=update_fields,
        )


class PriceAdjustmentLine(models.Model):
    """补差明细：逐结算行记录暂定价/终价、差价与质量调整差额。"""

    adjustment = models.ForeignKey(
        PriceAdjustment, on_delete=models.CASCADE,
        related_name='lines', verbose_name='补差单',
    )
    line_no = models.PositiveIntegerField(verbose_name='行号')
    settlement_line = models.ForeignKey(
        SettlementLine, on_delete=models.PROTECT,
        related_name='adjustment_lines', verbose_name='结算明细',
    )
    delivery_order = models.ForeignKey(
        DeliveryOrder, on_delete=models.PROTECT,
        related_name='price_adjustment_lines', verbose_name='提货单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='trade_price_adjustment_lines', verbose_name='物料',
    )
    qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='数量',
    )
    provisional_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='暂定单价',
    )
    final_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='最终单价',
    )
    price_amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='差价金额',
    )
    quality_delta = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='质量调整差额',
    )
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='补差金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')

    class Meta:
        verbose_name = '价格补差明细'
        verbose_name_plural = '价格补差明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.adjustment.doc_no}-{self.line_no}'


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