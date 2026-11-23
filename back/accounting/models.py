"""财务会计：科目/方案/期间（spec §5.2）、凭证/分录（§5.3）与进销发票（§5.4）。"""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import DocumentModel


def _quantize_money(value):
    return Decimal(value or 0).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class Account(models.Model):
    """会计科目（对标 C_ElementValue）：租户科目树，按准则分列，汇总科目不可直接记账。"""

    class Type(models.TextChoices):
        ASSET = 'asset', '资产'
        LIABILITY = 'liability', '负债'
        COMMON = 'common', '共同'
        EQUITY = 'equity', '所有者权益'
        COST = 'cost', '成本'
        REVENUE = 'revenue', '收入'
        EXPENSE = 'expense', '费用'

    class Direction(models.TextChoices):
        DEBIT = 'debit', '借方'
        CREDIT = 'credit', '贷方'

    class Standard(models.TextChoices):
        CAS2024 = 'cas2024', '企业会计准则（2024）'
        SMALL_BUSINESS = 'small_business', '小企业会计准则'

    standard = models.CharField(
        max_length=32, choices=Standard.choices, default=Standard.CAS2024,
        db_index=True, verbose_name='会计准则',
    )
    code = models.CharField(max_length=20, verbose_name='科目编码')
    name = models.CharField(max_length=100, verbose_name='科目名称')
    account_type = models.CharField(max_length=16, choices=Type.choices, verbose_name='科目类别')
    direction = models.CharField(max_length=8, choices=Direction.choices, verbose_name='余额方向')
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT,
        related_name='children', verbose_name='上级科目',
    )
    is_summary = models.BooleanField(default=False, verbose_name='汇总科目')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '会计科目'
        verbose_name_plural = '会计科目'
        ordering = ['standard', 'code']
        constraints = [
            models.UniqueConstraint(
                fields=['standard', 'code'], name='uniq_account_standard_code'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'

    @property
    def full_name(self):
        return f'{self.code} {self.name}'

    def clean(self):
        errors = {}
        if not (self.code or '').strip():
            errors['code'] = '科目编码不能为空'
        if self.parent_id:
            if self.parent_id == self.pk:
                errors['parent'] = '上级科目不能是自己'
            else:
                node = self.parent
                while node is not None:
                    if self.pk and node.pk == self.pk:
                        errors['parent'] = '科目层级存在循环'
                        break
                    node = node.parent
                if self.parent.account_type != self.account_type:
                    errors['parent'] = '上级科目的类别必须一致'
                if self.parent.standard != self.standard:
                    errors['parent'] = '上级科目必须属于同一准则'
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.direction:
            self.direction = (
                self.Direction.CREDIT
                if self.account_type in (self.Type.LIABILITY, self.Type.EQUITY, self.Type.REVENUE)
                else self.Direction.DEBIT
            )
        return super().save(*args, **kwargs)


class AcctSchema(models.Model):
    """会计方案（对标 C_AcctSchema）：每租户可多套，主账套唯一。

    用途区分主账套（业务唯一入账）、税务账套与管理账套（复制凭证 + 调整分录）。
    """

    class Costing(models.TextChoices):
        MOVING_AVERAGE = 'moving_average', '移动加权平均'
        FIFO = 'fifo', '先进先出'
        STANDARD = 'standard', '标准成本'

    class Purpose(models.TextChoices):
        PRIMARY = 'primary', '主账套（业务账）'
        TAX = 'tax', '税务账套'
        MANAGEMENT = 'management', '管理账套'

    name = models.CharField(max_length=64, unique=True, verbose_name='方案名称')
    standard = models.CharField(
        max_length=32, default=Account.Standard.CAS2024,
        choices=Account.Standard.choices, verbose_name='会计准则',
    )
    purpose = models.CharField(
        max_length=16, choices=Purpose.choices, default=Purpose.PRIMARY,
        verbose_name='账套用途',
        help_text='业务单据只过账到主账套；税务/管理账套用复制凭证与调整分录',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='acct_schemas', verbose_name='本位币',
    )
    costing_method = models.CharField(
        max_length=20, choices=Costing.choices, default=Costing.MOVING_AVERAGE,
        verbose_name='成本方法',
    )
    is_default = models.BooleanField(default=False, verbose_name='主账套')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '会计方案'
        verbose_name_plural = '会计方案'
        ordering = ['-is_default', 'id']

    def __str__(self):
        return f'{self.name}（{self.currency.code}）'

    def clean(self):
        if self.currency_id and not self.currency.is_active:
            raise ValidationError({'currency': '本位币未启用'})

    def save(self, *args, **kwargs):
        if self.purpose != self.Purpose.PRIMARY:
            self.is_default = False
        if self.is_default:
            self.purpose = self.Purpose.PRIMARY
            AcctSchema.objects.exclude(pk=self.pk).filter(is_default=True).update(is_default=False)
        return super().save(*args, **kwargs)


class SchemaDefaultAccount(models.Model):
    """账套默认科目映射（对标 C_AcctSchema_Default）。"""

    class Key(models.TextChoices):
        INVENTORY = 'inventory', '库存商品'
        GRIR = 'grir', '应付暂估（GRIR）'
        PAYABLE = 'payable', '应付账款'
        PREPAID = 'prepaid', '预付账款'
        ADVANCE_RECEIVED = 'advance_received', '预收款项（合同负债）'
        RECEIVABLE = 'receivable', '应收账款'
        REVENUE = 'revenue', '主营业务收入'
        COGS = 'cogs', '主营业务成本'
        TAX_INPUT = 'tax_input', '应交税费—进项税额'
        TAX_OUTPUT = 'tax_output', '应交税费—销项税额'
        TAX_PAYABLE = 'tax_payable', '应交税费—未交增值税'
        CASH = 'cash', '库存现金'
        BANK = 'bank', '银行存款'
        SUSPENSE = 'suspense', '暂记科目'
        FX_GAIN_LOSS = 'fx_gain_loss', '汇兑损益'
        RETAINED_EARNINGS = 'retained_earnings', '利润分配—未分配利润'
        CURRENT_YEAR_PROFIT = 'current_year_profit', '本年利润'
        PRODUCTION_WIP = 'production_wip', '生产成本—基本生产成本'
        LABOR_COST = 'labor_cost', '应付职工薪酬（生产工费贷方）'
        INVENTORY_ADJUSTMENT = 'inventory_adjustment', '待处理财产损溢'
        ROUNDING = 'rounding', '尾差调整'
        DISCOUNT = 'discount', '现金折扣'
        PRICE_VARIANCE = 'price_variance', '采购价差'
        PROJECT_COST = 'project_cost', '合同履约成本（项目成本）'
        FIXED_ASSET = 'fixed_asset', '固定资产原值'
        ACCUMULATED_DEPRECIATION = 'accumulated_depreciation', '累计折旧'
        DEPRECIATION_EXPENSE = 'depreciation_expense', '折旧费用'
        DISPOSAL_GAIN_LOSS = 'disposal_gain_loss', '资产处置损益（6115）'
        SALARY_EXPENSE = 'salary_expense', '工资费用（管理费用）'
        FREIGHT_EXPENSE = 'freight_expense', '销售费用—运输费（6403）'

    schema = models.ForeignKey(
        AcctSchema, on_delete=models.CASCADE,
        related_name='default_accounts', verbose_name='会计方案',
    )
    key = models.CharField(max_length=32, choices=Key.choices, verbose_name='科目用途')
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='schema_defaults', verbose_name='科目',
    )

    class Meta:
        verbose_name = '账套默认科目'
        verbose_name_plural = '账套默认科目'
        ordering = ['schema_id', 'key']
        constraints = [
            models.UniqueConstraint(fields=['schema', 'key'], name='uniq_schema_default_key'),
        ]

    def __str__(self):
        return f'{self.schema.name}:{self.key}->{self.account.code}'

    def clean(self):
        errors = {}
        if self.account_id:
            if self.account.is_summary:
                errors['account'] = '汇总科目不能用于过账'
            if not self.account.is_active:
                errors['account'] = '科目未启用'
        if errors:
            raise ValidationError(errors)


class CashFlowItem(models.Model):
    """现金流量表项目（直接法）：按经营/投资/筹资活动分组，流入流出分列。"""

    class Activity(models.TextChoices):
        OPERATING = 'operating', '经营活动'
        INVESTING = 'investing', '投资活动'
        FINANCING = 'financing', '筹资活动'

    class Direction(models.TextChoices):
        IN = 'in', '流入'
        OUT = 'out', '流出'

    code = models.CharField(max_length=32, unique=True, verbose_name='项目编码')
    name = models.CharField(max_length=100, verbose_name='项目名称')
    activity = models.CharField(
        max_length=16, choices=Activity.choices, verbose_name='活动类别',
    )
    direction = models.CharField(
        max_length=4, choices=Direction.choices, verbose_name='方向',
    )
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '现金流项目'
        verbose_name_plural = '现金流项目'
        ordering = ['activity', 'sort_order', 'code']

    def __str__(self):
        return f'{self.code} {self.name}'


class CashFlowAccountMap(models.Model):
    """科目→现金流项目映射：借方发生（付现）与贷方发生（收现）分别归类。"""

    account = models.OneToOneField(
        Account, on_delete=models.CASCADE,
        related_name='cash_flow_map', verbose_name='科目',
    )
    debit_item = models.ForeignKey(
        CashFlowItem, null=True, blank=True, on_delete=models.PROTECT,
        related_name='debit_accounts', verbose_name='借方现金流项目',
    )
    credit_item = models.ForeignKey(
        CashFlowItem, null=True, blank=True, on_delete=models.PROTECT,
        related_name='credit_accounts', verbose_name='贷方现金流项目',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '现金流科目映射'
        verbose_name_plural = '现金流科目映射'

    def __str__(self):
        return f'{self.account.code}->{self.debit_item_id or "-"}/{self.credit_item_id or "-"}'


class Period(models.Model):
    """会计期间（对标 C_Period）：默认开放，可关闭/永久关闭。"""

    class Status(models.TextChoices):
        OPEN = 'open', '开放'
        CLOSED = 'closed', '已关闭'
        PERMANENTLY_CLOSED = 'permanently_closed', '永久关闭'

    year = models.PositiveSmallIntegerField(verbose_name='会计年度')
    period_no = models.PositiveSmallIntegerField(verbose_name='期间号')
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(verbose_name='结束日期')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '会计期间'
        verbose_name_plural = '会计期间'
        ordering = ['-year', 'period_no']
        constraints = [
            models.UniqueConstraint(fields=['year', 'period_no'], name='uniq_period_year_no'),
        ]

    def __str__(self):
        return f'{self.year}-{self.period_no:02d}'

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError({'end_date': '结束日期不能早于开始日期'})

    def is_open_for(self, doc_type=''):
        """期间是否允许该单据类型过账：单据级控制优先，否则看期间状态。"""
        if self.status == self.Status.PERMANENTLY_CLOSED:
            return False
        if doc_type:
            override = self.controls.filter(doc_type=doc_type).first()
            if override is not None:
                return override.status == PeriodControl.Status.OPEN
        return self.status == self.Status.OPEN


class PeriodControl(models.Model):
    """期间-单据类型控制（对标 C_PeriodControl），覆盖期间默认状态。"""

    class Status(models.TextChoices):
        OPEN = 'open', '开放'
        CLOSED = 'closed', '关闭'

    period = models.ForeignKey(
        Period, on_delete=models.CASCADE,
        related_name='controls', verbose_name='会计期间',
    )
    doc_type = models.CharField(max_length=32, verbose_name='单据类型')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN, verbose_name='状态')

    class Meta:
        verbose_name = '期间单据控制'
        verbose_name_plural = '期间单据控制'
        ordering = ['period_id', 'doc_type']
        constraints = [
            models.UniqueConstraint(fields=['period', 'doc_type'], name='uniq_period_doc_control'),
        ]

    def __str__(self):
        return f'{self.period}:{self.doc_type}={self.status}'


class JournalBatch(models.Model):
    """凭证批（对标 GL_JournalBatch）：同一批手工凭证的分组与合计口径。"""

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='批次号')
    doc_date = models.DateField(verbose_name='业务日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '凭证批'
        verbose_name_plural = '凭证批'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return self.doc_no


class Journal(DocumentModel):
    """手工凭证（对标 GL_Journal）：借贷必平，过账生成 Fact/FactLine。"""

    doc_type = 'journal'

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='凭证号')
    doc_date = models.DateField(verbose_name='业务日期')
    batch = models.ForeignKey(
        JournalBatch, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='journals', verbose_name='凭证批',
    )
    period = models.ForeignKey(
        Period, null=True, blank=True, on_delete=models.PROTECT,
        related_name='journals', verbose_name='会计期间',
    )
    schema = models.ForeignKey(
        AcctSchema, on_delete=models.PROTECT,
        related_name='journals', verbose_name='会计方案',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='journals', verbose_name='源币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1,
        verbose_name='折算汇率', help_text='源币 → 本位币；本位币凭证固定为 1',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    copied_from = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='copies', verbose_name='复制来源凭证',
        help_text='从主账套复制到税务/管理账套时记录来源凭证',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='journals_created', verbose_name='制单人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='journals', verbose_name='所属组织',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '手工凭证'
        verbose_name_plural = '手工凭证'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.get_doc_status_display()}）'

    @property
    def total_debit(self):
        return sum((line.debit for line in self.lines.all()), start=0)

    @property
    def total_credit(self):
        return sum((line.credit for line in self.lines.all()), start=0)

    @property
    def is_balanced(self):
        return self.total_debit == self.total_credit

    def save(self, *args, **kwargs):
        if self.doc_date and self.period_id is None:
            period = Period.objects.filter(
                year=self.doc_date.year, period_no=self.doc_date.month,
            ).first()
            if period is not None:
                self.period = period
        return super().save(*args, **kwargs)

    def before_complete(self, operator=None, **ctx):
        """提交即校验：期间开放 + 借贷平衡 + 科目有效（不平衡/关期直接拒绝）。"""
        from common_doc.exceptions import DocActionError

        from . import services
        from .budget import check_budget

        try:
            services.period_is_open(self.doc_date, self.doc_type)
            validate_journal(self)
            rate = Decimal('1')
            if self.currency_id != self.schema.currency_id:
                rate = Decimal(self.conversion_rate or 1)
            lines = list(self.lines.select_related('account'))
            foreign = [
                f'{line.account.code} {line.account.name}' for line in lines
                if line.account.standard != self.schema.standard
            ]
            if foreign:
                raise DocActionError(
                    f'科目不属于本账套准则（{self.schema.get_standard_display()}）：'
                    f'{", ".join(foreign[:5])}',
                    code='journal_not_postable', field='lines',
                )
            check_budget(
                schema=self.schema,
                date_acct=self.doc_date,
                rows=[
                    (
                        line.account,
                        line.org or self.org,
                        _quantize_money(line.debit * rate),
                        _quantize_money(line.credit * rate),
                    )
                    for line in lines
                ],
                doc_type=self.doc_type,
                doc_id=self.pk,
                doc_no=self.doc_no,
                description=self.description or '',
            )
        except services.AccountingError as exc:
            raise DocActionError(str(exc), code='journal_not_postable', field='lines') from exc

    def before_reverse(self, operator=None, **ctx):
        from common_doc.doc_status import Posted
        from common_doc.exceptions import DocActionError
        from common_doc.registry import get_posting_adapter

        if get_posting_adapter(self.doc_type) is None:
            raise DocActionError('凭证未注册过账适配器', code='journal_not_postable', field='doc_status')
        if self.posted != Posted.POSTED:
            raise DocActionError('凭证未过账，无需冲销', code='journal_not_postable', field='posted')

    def after_reverse(self, operator=None, **ctx):
        from .posting import reverse_journal

        reverse_journal(self)


class JournalLine(models.Model):
    """凭证明细行（对标 GL_JournalLine）：单行只填借或贷一边。"""

    journal = models.ForeignKey(
        Journal, on_delete=models.CASCADE,
        related_name='lines', verbose_name='凭证',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='journal_lines', verbose_name='科目',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='借方金额')
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='贷方金额')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.PROTECT,
        related_name='journal_lines', verbose_name='往来单位',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='journal_lines', verbose_name='产品',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='journal_lines', verbose_name='组织',
    )

    class Meta:
        verbose_name = '凭证明细'
        verbose_name_plural = '凭证明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.journal.doc_no}-{self.line_no} {self.account.code}'

    def clean(self):
        errors = {}
        if (self.debit or 0) < 0:
            errors['debit'] = '借方金额不能为负数'
        if (self.credit or 0) < 0:
            errors['credit'] = '贷方金额不能为负数'
        if (self.debit or 0) > 0 and (self.credit or 0) > 0:
            errors['credit'] = '同一行不能同时填写借方和贷方'
        if errors:
            raise ValidationError(errors)


class Fact(models.Model):
    """过账事实头（对标 Fact_Acct 的抬头口径）：单据 × 方案 × 过账类型。"""

    class PostingType(models.TextChoices):
        ACTUAL = 'actual', '实际'
        BUDGET = 'budget', '预算'
        COMMITMENT = 'commitment', '承诺'
        RESERVATION = 'reservation', '预留'

    class Kind(models.TextChoices):
        ORIGINAL = 'original', '原始分录'
        REVERSAL = 'reversal', '冲销分录'

    doc_type = models.CharField(max_length=32, verbose_name='源单据类型')
    doc_id = models.PositiveBigIntegerField(verbose_name='源单据ID')
    doc_no = models.CharField(max_length=32, blank=True, default='', verbose_name='源单据号')
    schema = models.ForeignKey(
        AcctSchema, on_delete=models.PROTECT,
        related_name='facts', verbose_name='会计方案',
    )
    posting_type = models.CharField(
        max_length=16, choices=PostingType.choices, default=PostingType.ACTUAL,
        verbose_name='过账类型',
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.ORIGINAL, verbose_name='分录类型')
    reversal_of = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='reversals', verbose_name='被冲销分录',
    )
    date_acct = models.DateField(verbose_name='记账日期')
    period = models.ForeignKey(
        Period, on_delete=models.PROTECT,
        related_name='facts', verbose_name='会计期间',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='facts', verbose_name='源币种',
    )
    conversion_rate = models.DecimalField(max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='facts', verbose_name='组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='facts_created', verbose_name='过账人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '过账事实'
        verbose_name_plural = '过账事实'
        ordering = ['-date_acct', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['doc_type', 'doc_id', 'schema', 'posting_type', 'kind'],
                name='uniq_fact_source',
            ),
        ]
        indexes = [
            models.Index(fields=['doc_type', 'doc_id'], name='idx_fact_source'),
            models.Index(fields=['date_acct', 'schema'], name='idx_fact_date_schema'),
        ]

    def __str__(self):
        return f'{self.doc_type}:{self.doc_no or self.doc_id}@{self.date_acct}'


class FactLine(models.Model):
    """分录行（对标 Fact_Acct）：源币/本位币双金额 + 组织/往来/产品段值。"""

    fact = models.ForeignKey(
        Fact, on_delete=models.CASCADE,
        related_name='lines', verbose_name='过账事实',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='fact_lines', verbose_name='科目',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    amount_source_dr = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='源币借方',
    )
    amount_source_cr = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='源币贷方',
    )
    amount_acct_dr = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='本位币借方',
    )
    amount_acct_cr = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='本位币贷方',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='数量')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.PROTECT,
        related_name='fact_lines', verbose_name='往来单位',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='fact_lines', verbose_name='产品',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='fact_lines', verbose_name='组织',
    )
    source_line_id = models.PositiveBigIntegerField(null=True, blank=True, verbose_name='源单据行ID')

    class Meta:
        verbose_name = '分录行'
        verbose_name_plural = '分录行'
        ordering = ['line_no', 'id']
        indexes = [
            models.Index(fields=['account', 'fact'], name='idx_factline_account'),
        ]

    def __str__(self):
        return f'{self.account.code} dr={self.amount_acct_dr} cr={self.amount_acct_cr}'


class Invoice(DocumentModel):
    """进销发票（对标 C_Invoice）：采购/销售共用一张单据模型，方向决定过账分录。"""

    class Direction(models.TextChoices):
        PURCHASE = 'purchase', '采购发票'
        SALES = 'sales', '销售发票'

    doc_type = 'invoice'

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='发票号')
    direction = models.CharField(max_length=16, choices=Direction.choices, verbose_name='发票方向')
    doc_date = models.DateField(verbose_name='业务日期')
    period = models.ForeignKey(
        Period, null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoices', verbose_name='会计期间',
    )
    schema = models.ForeignKey(
        AcctSchema, on_delete=models.PROTECT,
        related_name='invoices', verbose_name='会计方案',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='invoices', verbose_name='源币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1,
        verbose_name='折算汇率', help_text='源币 → 本位币；本位币发票固定为 1',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='invoices', verbose_name='往来单位',
    )
    # M3-3 采购发票增强：供应商发票号 / 账期 / 关联采购单 / 红字退货
    partner_ref = models.CharField(
        max_length=64, blank=True, default='', verbose_name='供应商发票号',
    )
    payment_term = models.ForeignKey(
        'finance.PaymentTerm', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoices', verbose_name='账期',
    )
    purchase_order = models.ForeignKey(
        'purchase.PurchaseOrder', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoices', verbose_name='采购单',
    )
    sales_order = models.ForeignKey(
        'sales.SalesOrder', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoices', verbose_name='销售订单',
    )
    is_return = models.BooleanField(default=False, verbose_name='红字（退货）')
    return_of = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='returns', verbose_name='原发票',
    )
    # 销售退货：冲减原发票应收的金额 + 冲减后仍有余额时生成的客户退款应付
    return_ar_adjusted = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='冲减应收金额',
    )
    refund_payable = models.ForeignKey(
        'finance.Payable', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_return_invoices', verbose_name='退货退款应付',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoices_created', verbose_name='制单人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoices', verbose_name='所属组织',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '进销发票'
        verbose_name_plural = '进销发票'
        ordering = ['-doc_date', '-id']
        indexes = [
            models.Index(fields=['direction', 'doc_status'], name='idx_invoice_direction'),
        ]

    def __str__(self):
        return f'{self.doc_no}（{self.get_direction_display()}）'

    @property
    def net_amount(self):
        return sum((line.net_amount for line in self.lines.all()), Decimal('0'))

    @property
    def tax_amount(self):
        return sum((line.tax_amount for line in self.lines.all()), Decimal('0'))

    @property
    def total_amount(self):
        return self.net_amount + self.tax_amount

    @property
    def is_matched(self):
        """采购发票是否挂三单匹配对象（采购单或明细已关联）。"""
        return bool(self.purchase_order_id) or any(
            line.purchase_order_item_id for line in self.lines.all()
        )

    def save(self, *args, **kwargs):
        if self.doc_date and self.period_id is None:
            period = Period.objects.filter(
                year=self.doc_date.year, period_no=self.doc_date.month,
            ).first()
            if period is not None:
                self.period = period
        return super().save(*args, **kwargs)

    def before_complete(self, operator=None, **ctx):
        from common_doc.exceptions import DocActionError

        from . import services
        from .budget import check_entries

        try:
            if self.schema.purpose != AcctSchema.Purpose.PRIMARY:
                raise DocActionError(
                    '业务单据只能过账到主账套，税务/管理账套请使用复制凭证与调整分录',
                    code='invoice_not_postable', field='schema',
                )
            services.period_is_open(self.doc_date, self.doc_type)
            validate_invoice(self)
            if self.direction == Invoice.Direction.PURCHASE and not self.is_return:
                from procurement.services import run_match

                if self.purchase_order_id or self.is_matched:
                    run_match(self)
            self.build_payment_schedule()
            from .budget import active_budget_exists, check_entries

            if active_budget_exists(self.schema_id, self.doc_date.year):
                from .posting import _invoice_entries

                rate = Decimal('1')
                if self.currency_id != self.schema.currency_id:
                    rate = Decimal(self.conversion_rate or 1)
                check_entries(
                    schema=self.schema,
                    date_acct=self.doc_date,
                    entries=_invoice_entries(self),
                    doc_type=self.doc_type,
                    doc_id=self.pk,
                    doc_no=self.doc_no,
                    description=self.description or '',
                    default_org=self.org,
                    conversion_rate=rate,
                )
        except services.AccountingError as exc:
            raise DocActionError(str(exc), code='invoice_not_postable', field='lines') from exc

    def before_reverse(self, operator=None, **ctx):
        from common_doc.doc_status import Posted
        from common_doc.exceptions import DocActionError
        from common_doc.registry import get_posting_adapter

        if get_posting_adapter(self.doc_type) is None:
            raise DocActionError('发票未注册过账适配器', code='invoice_not_postable', field='doc_status')
        if self.posted != Posted.POSTED:
            raise DocActionError('发票未过账，无需冲销', code='invoice_not_postable', field='posted')

        if self.direction == Invoice.Direction.SALES and not self.is_return:
            if self.returns.filter(
                doc_status__in=(DocStatus.COMPLETED, DocStatus.CLOSED),
            ).exists():
                raise DocActionError(
                    '该发票已有退货红字发票，不能冲销原发票',
                    code='invoice_has_returns', field='doc_status',
                )

        from finance.models import Receivable

        receivable = Receivable.objects.filter(sales_invoice=self).first()
        if receivable is not None and (
            receivable.payment_allocations.exists() or receivable.allocation_lines.exists()
        ):
            raise DocActionError(
                '该发票应收已核销，不能冲销发票', code='invoice_receivable_allocated', field='doc_status',
            )

    def after_reverse(self, operator=None, **ctx):
        from .posting import reverse_invoice

        reverse_invoice(self)

    def build_payment_schedule(self):
        """按账期生成付款计划（幂等）：已有计划不覆盖，无账期默认 0 天到期。"""
        if self.pay_schedules.exists():
            return
        from datetime import timedelta

        days = self.payment_term.net_days if self.payment_term_id else 0
        InvoicePaySchedule.objects.create(
            invoice=self, seq=1, due_date=self.doc_date + timedelta(days=days or 0),
            amount=self.total_amount,
        )


class InvoicePaySchedule(models.Model):
    """发票付款计划（对标 C_InvoicePaySchedule）：按账期/分期生成的到期计划行。"""

    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE,
        related_name='pay_schedules', verbose_name='发票',
    )
    seq = models.PositiveSmallIntegerField(default=1, verbose_name='序号')
    due_date = models.DateField(verbose_name='到期日')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='计划金额')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '发票付款计划'
        verbose_name_plural = '发票付款计划'
        ordering = ['invoice_id', 'seq']
        unique_together = [['invoice', 'seq']]

    def __str__(self):
        return f'{self.invoice.doc_no}#{self.seq} {self.due_date} {self.amount}'


class InvoiceLine(models.Model):
    """发票明细：数量 × 单价 = 不含税金额，行税额按税率单独计算。"""

    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE,
        related_name='lines', verbose_name='发票',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='产品',
    )
    sku = models.ForeignKey(
        'products.Sku', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='SKU',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    quantity = models.DecimalField(max_digits=18, decimal_places=4, default=1, verbose_name='数量')
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, default=0, verbose_name='不含税单价')
    tax_rate = models.DecimalField(max_digits=6, decimal_places=4, default=0, verbose_name='税率')
    # M3-3 三单匹配：发票行 ↔ 采购单行 ↔ 收货行，以及税种主数据
    purchase_order_item = models.ForeignKey(
        'purchase.PurchaseOrderItem', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='采购单行',
    )
    sales_order_item = models.ForeignKey(
        'sales.SalesOrderItem', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='销售订单行',
    )
    inout_line = models.ForeignKey(
        'warehouse.InOutLine', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='收货行',
    )
    tax = models.ForeignKey(
        'finance.Tax', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_lines', verbose_name='税种',
    )

    class Meta:
        verbose_name = '发票明细'
        verbose_name_plural = '发票明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.invoice.doc_no}-{self.line_no} {self.product_id}'

    def save(self, *args, **kwargs):
        """选择税种时自动带出税率（未显式填写时）。"""
        if self.tax_id and not self.tax_rate:
            self.tax_rate = self.tax.rate
        return super().save(*args, **kwargs)

    @property
    def net_amount(self):
        return (self.quantity * self.unit_price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def tax_amount(self):
        return (self.net_amount * self.tax_rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def validate_invoice(invoice):
    """发票可过账校验：非空、数量/单价/税率合法、金额大于 0、外币汇率。"""
    from .services import AccountingError

    lines = list(invoice.lines.select_related('product'))
    if not lines:
        raise AccountingError('发票至少需要一行明细')
    total = Decimal('0')
    for line in lines:
        label = line.line_no or line.pk
        if line.product_id is None:
            raise AccountingError(f'第 {label} 行缺少产品')
        if line.quantity <= 0:
            raise AccountingError(f'第 {label} 行数量必须大于 0')
        if line.unit_price < 0:
            raise AccountingError(f'第 {label} 行单价不能为负数')
        if line.tax_rate < 0 or line.tax_rate >= 1:
            raise AccountingError(f'第 {label} 行税率必须在 [0, 1) 之间')
        total += line.net_amount
    if total <= 0:
        raise AccountingError('发票不含税金额必须大于 0')
    if invoice.currency_id != invoice.schema.currency_id:
        if invoice.conversion_rate is None or invoice.conversion_rate <= 0:
            raise AccountingError('外币发票必须填写大于 0 的折算汇率')
    return total


def validate_journal(journal):
    """凭证可过账校验：非空、单边、明细科目、借贷平衡、外币汇率。"""
    from .services import AccountingError

    lines = list(journal.lines.select_related('account'))
    if not lines:
        raise AccountingError('凭证至少需要一行分录')
    total_debit = 0
    total_credit = 0
    for line in lines:
        if line.debit < 0 or line.credit < 0:
            raise AccountingError(f'第 {line.line_no or line.pk} 行金额不能为负数')
        if line.debit > 0 and line.credit > 0:
            raise AccountingError(f'第 {line.line_no or line.pk} 行不能同时填写借方和贷方')
        account = line.account
        if account.is_summary:
            raise AccountingError(f'科目 {account.code} 是汇总科目，不能直接记账')
        if not account.is_active:
            raise AccountingError(f'科目 {account.code} 未启用，不能记账')
        total_debit += line.debit
        total_credit += line.credit
    if total_debit <= 0 or total_credit <= 0:
        raise AccountingError('凭证必须同时包含借方和贷方金额')
    if total_debit != total_credit:
        raise AccountingError(f'借贷不平衡：借方 {total_debit} ≠ 贷方 {total_credit}')
    if journal.currency_id != journal.schema.currency_id:
        if journal.conversion_rate is None or journal.conversion_rate <= 0:
            raise AccountingError('外币凭证必须填写大于 0 的折算汇率')
    return total_debit


class Budget(models.Model):
    """预算（spec §5.8）：按年度 + 可选组织编制，控制模式 不控制/预警/拦截。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '启用'
        CLOSED = 'closed', '已关闭'

    class Control(models.TextChoices):
        OFF = 'off', '不控制'
        WARN = 'warn', '预警'
        BLOCK = 'block', '拦截'

    code = models.CharField(max_length=32, unique=True, verbose_name='预算编码')
    name = models.CharField(max_length=100, verbose_name='预算名称')
    schema = models.ForeignKey(
        AcctSchema, on_delete=models.PROTECT,
        related_name='budgets', verbose_name='会计方案',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='budgets', verbose_name='组织',
    )
    year = models.PositiveSmallIntegerField(verbose_name='预算年度')
    control_mode = models.CharField(
        max_length=8, choices=Control.choices, default=Control.WARN, verbose_name='控制模式',
    )
    status = models.CharField(
        max_length=8, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='budgets_created', verbose_name='编制人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '预算'
        verbose_name_plural = '预算'
        ordering = ['-year', 'code']
        indexes = [models.Index(fields=['schema', 'year', 'status'], name='idx_budget_schema_year')]

    def __str__(self):
        return f'{self.code} {self.name}（{self.year}）'


class BudgetLine(models.Model):
    """预算明细：科目 × 期间（0 表示全年）的预算金额。"""

    budget = models.ForeignKey(
        Budget, on_delete=models.CASCADE,
        related_name='lines', verbose_name='预算',
    )
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='budget_lines', verbose_name='科目',
    )
    period_no = models.PositiveSmallIntegerField(default=0, verbose_name='期间号')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='预算金额')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='说明')

    class Meta:
        verbose_name = '预算明细'
        verbose_name_plural = '预算明细'
        ordering = ['account_id', 'period_no']
        constraints = [
            models.UniqueConstraint(
                fields=['budget', 'account', 'period_no'],
                name='uniq_budget_line',
            ),
        ]

    def __str__(self):
        return f'{self.budget.code}-{self.account.code}@{self.period_no or "全年"} {self.amount}'


class BudgetAlert(models.Model):
    """预算预警留痕：预警模式下每次超预算过账记录一条。"""

    budget = models.ForeignKey(
        Budget, on_delete=models.CASCADE,
        related_name='alerts', verbose_name='预算',
    )
    line = models.ForeignKey(
        BudgetLine, on_delete=models.CASCADE,
        related_name='alerts', verbose_name='预算明细',
    )
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='budget_alerts', verbose_name='科目',
    )
    year = models.PositiveSmallIntegerField(verbose_name='年度')
    period_no = models.PositiveSmallIntegerField(default=0, verbose_name='期间号')
    budget_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='预算金额')
    actual_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='实际发生')
    committed_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='承诺金额')
    document_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='本次过账')
    over_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='超出金额')
    control_mode = models.CharField(max_length=8, verbose_name='控制模式')
    doc_type = models.CharField(max_length=32, blank=True, default='', verbose_name='源单据类型')
    doc_id = models.PositiveBigIntegerField(null=True, blank=True, verbose_name='源单据ID')
    doc_no = models.CharField(max_length=50, blank=True, default='', verbose_name='源单据号')
    message = models.CharField(max_length=300, blank=True, default='', verbose_name='预警内容')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '预算预警'
        verbose_name_plural = '预算预警'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['budget', 'created_at'], name='idx_budget_alert_budget')]

    def __str__(self):
        return f'{self.budget.code} {self.account.code} 超 {self.over_amount}'


class Distribution(models.Model):
    """费用分摊（spec §5.8）：按比例把归集科目余额分摊到目标科目/组织/产品。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        EXECUTED = 'executed', '已分摊'

    code = models.CharField(max_length=32, unique=True, verbose_name='分摊编码')
    name = models.CharField(max_length=100, verbose_name='分摊名称')
    schema = models.ForeignKey(
        AcctSchema, on_delete=models.PROTECT,
        related_name='distributions', verbose_name='会计方案',
    )
    doc_date = models.DateField(verbose_name='分摊日期')
    period = models.ForeignKey(
        Period, null=True, blank=True, on_delete=models.PROTECT,
        related_name='distributions', verbose_name='会计期间',
    )
    source_account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='distribution_sources', verbose_name='归集科目',
    )
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='分摊总额')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='distributions', verbose_name='组织',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    journal = models.ForeignKey(
        Journal, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='distributions', verbose_name='分摊凭证',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='distributions_created', verbose_name='制单人',
    )
    executed_at = models.DateTimeField(null=True, blank=True, verbose_name='分摊时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '费用分摊'
        verbose_name_plural = '费用分摊'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.code} {self.name}（{self.total_amount}）'


class DistributionLine(models.Model):
    """分摊明细：目标科目/组织/产品 + 分摊比例。"""

    distribution = models.ForeignKey(
        Distribution, on_delete=models.CASCADE,
        related_name='lines', verbose_name='分摊',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT,
        related_name='distribution_lines', verbose_name='目标科目',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='distribution_lines', verbose_name='目标组织',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='distribution_lines', verbose_name='目标产品',
    )
    percentage = models.DecimalField(max_digits=9, decimal_places=4, default=0, verbose_name='分摊比例%')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='分摊金额')
    note = models.CharField(max_length=200, blank=True, default='', verbose_name='说明')

    class Meta:
        verbose_name = '分摊明细'
        verbose_name_plural = '分摊明细'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.distribution.code}-{self.account.code} {self.percentage}%'
