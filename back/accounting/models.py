"""财务会计主数据：科目 / 会计方案 / 会计期间（Compiere M1，spec §5.2）。"""
from django.core.exceptions import ValidationError
from django.db import models


class Account(models.Model):
    """会计科目（对标 C_ElementValue）：租户科目树，汇总科目不可直接记账。"""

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

    code = models.CharField(max_length=20, unique=True, verbose_name='科目编码')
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
        ordering = ['code']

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
    """会计方案（对标 C_AcctSchema）：每租户可多套，主账套唯一。"""

    class Costing(models.TextChoices):
        MOVING_AVERAGE = 'moving_average', '移动加权平均'
        FIFO = 'fifo', '先进先出'
        STANDARD = 'standard', '标准成本'

    name = models.CharField(max_length=64, unique=True, verbose_name='方案名称')
    standard = models.CharField(max_length=32, default='cas2024', verbose_name='会计准则')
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
        if self.is_default:
            AcctSchema.objects.exclude(pk=self.pk).filter(is_default=True).update(is_default=False)
        return super().save(*args, **kwargs)


class SchemaDefaultAccount(models.Model):
    """账套默认科目映射（对标 C_AcctSchema_Default）。"""

    class Key(models.TextChoices):
        INVENTORY = 'inventory', '库存商品'
        GRIR = 'grir', '应付暂估（GRIR）'
        PAYABLE = 'payable', '应付账款'
        PREPAID = 'prepaid', '预付账款'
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
        INVENTORY_ADJUSTMENT = 'inventory_adjustment', '待处理财产损溢'
        ROUNDING = 'rounding', '尾差调整'
        DISCOUNT = 'discount', '现金折扣'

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
