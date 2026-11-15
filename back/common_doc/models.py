"""统一单据模型基类（新单据）、旧单据影子字段派生（D26，spec §3.3）与 UOM/汇率主数据（§4.5/§4.6）。"""
from django.core.exceptions import ValidationError
from django.db import models

from .doc_status import DocStatus, Posted


class DocStateFields(models.Model):
    doc_status = models.CharField(
        max_length=2, choices=DocStatus.choices, default=DocStatus.DRAFTED,
        db_index=True, verbose_name='单据状态',
    )
    posted = models.CharField(
        max_length=1, choices=Posted.choices, default=Posted.NOT_POSTED,
        verbose_name='过账状态',
    )
    posting_note = models.TextField(blank=True, default='', verbose_name='过账备注')

    class Meta:
        abstract = True


class DocumentModel(DocStateFields):
    """新单据基类：doc_status 由 common_doc.engine.apply_action 驱动。

    doc_type 用于过账适配器注册表查找；approval_doc_type 设为 workflow 的 doc_type
    即接入审批门（complete 命中策略时转 InProgress 等审批回调）。
    """

    doc_type = None
    approval_doc_type = None

    class Meta:
        abstract = True

    def approval_context(self):
        """审批策略条件上下文（amount/quantity/partner_id/sku_id 等）。"""
        return {}


class ShadowDocStatusMixin(DocStateFields):
    """旧单据影子字段：旧 status 仍是唯一事实源，doc_status 由 save() 派生。

    不用 post_save 信号：四个旧单据的状态写入全部走 save(update_fields=[...]) 白名单，
    信号里改 instance 不落库，补一次 save 又会二次触发全局 audit（audit/signals.py 无 sender 过滤）。
    在 save() 内派生并补进 update_fields，单条 UPDATE、原子、不重复审计。
    """

    DOC_STATUS_MAP = {}

    class Meta:
        abstract = True

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        self.doc_status = self.DOC_STATUS_MAP.get(self.status, DocStatus.DRAFTED)
        if update_fields is not None and 'status' in update_fields and 'doc_status' not in update_fields:
            update_fields = list(update_fields) + ['doc_status']
        return super().save(
            force_insert=force_insert, force_update=force_update,
            using=using, update_fields=update_fields,
        )


class UOM(models.Model):
    """计量单位（对标 C_UOM）。is_base 标记所属类别的基准单位，数量最终折算到基准单位入库。"""

    name = models.CharField(max_length=32, verbose_name='名称')
    symbol = models.CharField(max_length=8, unique=True, verbose_name='符号')
    precision = models.PositiveSmallIntegerField(default=2, verbose_name='数量精度')
    is_base = models.BooleanField(default=False, verbose_name='基准单位')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '计量单位'
        verbose_name_plural = '计量单位'
        ordering = ['symbol']

    def __str__(self):
        return f'{self.name}({self.symbol})'

    def clean(self):
        if not self.symbol.strip():
            raise ValidationError({'symbol': '符号不能为空'})


class UOMConversion(models.Model):
    """单位换算（对标 C_UOM_Conversion）：to = from * multiply / divide。"""

    from_uom = models.ForeignKey(
        UOM, on_delete=models.CASCADE, related_name='conversions_out', verbose_name='源单位',
    )
    to_uom = models.ForeignKey(
        UOM, on_delete=models.CASCADE, related_name='conversions_in', verbose_name='目标单位',
    )
    multiply = models.DecimalField(max_digits=18, decimal_places=8, default=1, verbose_name='乘率')
    divide = models.DecimalField(max_digits=18, decimal_places=8, default=1, verbose_name='除率')

    class Meta:
        verbose_name = '单位换算'
        verbose_name_plural = '单位换算'
        ordering = ['from_uom_id', 'to_uom_id']
        constraints = [
            models.UniqueConstraint(fields=['from_uom', 'to_uom'], name='uniq_uom_conversion_pair'),
        ]

    def __str__(self):
        return f'{self.from_uom.symbol}->{self.to_uom.symbol}'

    def clean(self):
        errors = {}
        if self.from_uom_id and self.from_uom_id == self.to_uom_id:
            errors['to_uom'] = '目标单位不能与源单位相同'
        if self.multiply is not None and self.multiply <= 0:
            errors['multiply'] = '乘率必须大于 0'
        if self.divide is not None and self.divide <= 0:
            errors['divide'] = '除率必须大于 0'
        if errors:
            raise ValidationError(errors)


class Currency(models.Model):
    """币种（对标 C_Currency）。is_base 标记租户本位币，汇率折算的最终目标。"""

    code = models.CharField(max_length=3, unique=True, verbose_name='ISO 代码')
    name = models.CharField(max_length=32, verbose_name='名称')
    symbol = models.CharField(max_length=8, blank=True, default='', verbose_name='符号')
    precision = models.PositiveSmallIntegerField(default=2, verbose_name='金额精度')
    is_base = models.BooleanField(default=False, verbose_name='本位币')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '币种'
        verbose_name_plural = '币种'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'

    def clean(self):
        self.code = (self.code or '').strip().upper()
        if len(self.code) != 3:
            raise ValidationError({'code': 'ISO 代码须为 3 位字母'})


class RateType(models.TextChoices):
    SPOT = 'spot', '即期汇率'
    COMPANY = 'company', '公司汇率'
    AVERAGE = 'average', '平均汇率'


class ConversionRate(models.Model):
    """汇率（对标 C_ConversionRate）：to_amount = from_amount * multiply / divide。

    按 rate_date 取「不晚于业务日期」的最新一条；同向记录不存在时用反向记录取倒数。
    """

    from_currency = models.ForeignKey(
        Currency, on_delete=models.CASCADE, related_name='rates_out', verbose_name='源币种',
    )
    to_currency = models.ForeignKey(
        Currency, on_delete=models.CASCADE, related_name='rates_in', verbose_name='目标币种',
    )
    rate_date = models.DateField(verbose_name='生效日期')
    rate_type = models.CharField(
        max_length=16, choices=RateType.choices, default=RateType.SPOT, verbose_name='汇率类型',
    )
    multiply = models.DecimalField(max_digits=18, decimal_places=8, default=1, verbose_name='乘率')
    divide = models.DecimalField(max_digits=18, decimal_places=8, default=1, verbose_name='除率')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '汇率'
        verbose_name_plural = '汇率'
        ordering = ['from_currency_id', 'to_currency_id', '-rate_date']
        constraints = [
            models.UniqueConstraint(
                fields=['from_currency', 'to_currency', 'rate_date', 'rate_type'],
                name='uniq_conversion_rate',
            ),
        ]

    def __str__(self):
        return f'{self.from_currency.code}->{self.to_currency.code}@{self.rate_date}'

    def clean(self):
        errors = {}
        if self.from_currency_id and self.from_currency_id == self.to_currency_id:
            errors['to_currency'] = '目标币种不能与源币种相同'
        if self.multiply is not None and self.multiply <= 0:
            errors['multiply'] = '乘率必须大于 0'
        if self.divide is not None and self.divide <= 0:
            errors['divide'] = '除率必须大于 0'
        if errors:
            raise ValidationError(errors)
