"""价格主数据（Spec §7.1）：价目表/版本/商品价格/折扣方案。

M3 只启用 fixed 定价；floating/pending/locked 为下一期大宗交易预留，
由 services.register_formula_resolver 扩展，不在模型层硬编码。
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class PriceList(models.Model):
    """价目表（对标 M_PriceList）：采购/销售两类，多币种，可挂默认折扣方案。"""

    class ListType(models.TextChoices):
        PURCHASE = 'purchase', '采购价目表'
        SALES = 'sales', '销售价目表'

    code = models.CharField(max_length=32, unique=True, verbose_name='价目表编码')
    name = models.CharField(max_length=64, verbose_name='名称')
    list_type = models.CharField(
        max_length=10, choices=ListType.choices, default=ListType.SALES,
        verbose_name='类型',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='price_lists', verbose_name='币种',
    )
    discount_schema = models.ForeignKey(
        'pricing.DiscountSchema', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='price_lists', verbose_name='默认折扣方案',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    priority = models.IntegerField(
        default=0, verbose_name='取价优先级',
        help_text='数值越大越优先；同优先级按创建顺序',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='price_lists', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='price_lists_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '价目表'
        verbose_name_plural = '价目表'
        ordering = ['-priority', 'code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class PriceListVersion(models.Model):
    """价目表版本（对标 M_PriceList_Version）：按有效期生效，支持定价模式扩展点。"""

    class PricingMode(models.TextChoices):
        FIXED = 'fixed', '固定价'
        FLOATING = 'floating', '基准价+升贴水（预留）'
        PENDING = 'pending', '暂定价（预留）'
        LOCKED = 'locked', '锁价（预留）'

    price_list = models.ForeignKey(
        PriceList, on_delete=models.CASCADE,
        related_name='versions', verbose_name='价目表',
    )
    version_no = models.PositiveIntegerField(default=1, verbose_name='版本号')
    valid_from = models.DateField(verbose_name='生效日期')
    valid_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    pricing_mode = models.CharField(
        max_length=12, choices=PricingMode.choices, default=PricingMode.FIXED,
        verbose_name='定价模式',
        help_text='M3 仅固定价；浮动/暂定/锁价为大宗交易预留',
    )
    formula_params = models.JSONField(
        default=dict, blank=True, verbose_name='公式参数',
        help_text='预留：指数编码、升贴水、采样窗口等',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '价目表版本'
        verbose_name_plural = '价目表版本'
        ordering = ['-valid_from', '-version_no']
        constraints = [
            models.UniqueConstraint(
                fields=['price_list', 'version_no'], name='uniq_price_list_version',
            ),
        ]

    def __str__(self):
        return f'{self.price_list.code} v{self.version_no}'

    def clean(self):
        if self.valid_to and self.valid_to < self.valid_from:
            raise ValidationError({'valid_to': '失效日期不能早于生效日期'})


class ProductPrice(models.Model):
    """商品价格（对标 M_ProductPrice）：SKU × 单位 × 起订量 × 客户，支持阶梯与一客一价。"""

    version = models.ForeignKey(
        PriceListVersion, on_delete=models.CASCADE,
        related_name='prices', verbose_name='价目表版本',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='product_prices', verbose_name='SKU',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.CASCADE,
        related_name='product_prices', verbose_name='指定客户',
        help_text='留空为通用价；指定客户时优先于通用价',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='product_prices', verbose_name='计价单位',
        help_text='留空按商品基本单位',
    )
    min_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='起订数量',
        help_text='达到该数量时适用本行价格，用于阶梯价',
    )
    price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='单价')
    discount_schema = models.ForeignKey(
        'pricing.DiscountSchema', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='product_prices', verbose_name='折扣方案',
        help_text='留空用价目表默认折扣方案',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '商品价格'
        verbose_name_plural = '商品价格'
        ordering = ['sku_id', 'min_qty', 'id']
        indexes = [
            models.Index(fields=['version', 'sku'], name='idx_price_version_sku'),
        ]

    def __str__(self):
        return f'{self.sku.code} @ {self.price}'

    def clean(self):
        if self.min_qty is not None and self.min_qty < 0:
            raise ValidationError({'min_qty': '起订数量不能为负数'})
        if self.price is not None and self.price < 0:
            raise ValidationError({'price': '单价不能为负数'})


class DiscountSchema(models.Model):
    """折扣方案（对标 M_DiscountSchema）：阶梯/品类/客户三类规则。"""

    class SchemaType(models.TextChoices):
        TIERED = 'tiered', '阶梯折扣'
        CATEGORY = 'category', '按品类'
        PARTNER = 'partner', '按客户'

    code = models.CharField(max_length=32, unique=True, verbose_name='方案编码')
    name = models.CharField(max_length=64, verbose_name='名称')
    schema_type = models.CharField(
        max_length=12, choices=SchemaType.choices, default=SchemaType.TIERED,
        verbose_name='折扣类型',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '折扣方案'
        verbose_name_plural = '折扣方案'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class DiscountBreak(models.Model):
    """折扣档（对标 M_DiscountSchemaBreak）：数量区间 + 折扣百分比（%）。"""

    schema = models.ForeignKey(
        DiscountSchema, on_delete=models.CASCADE,
        related_name='breaks', verbose_name='折扣方案',
    )
    seq = models.PositiveSmallIntegerField(default=1, verbose_name='序号')
    min_qty = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='起始数量',
    )
    max_qty = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, verbose_name='结束数量',
        help_text='留空表示不封顶',
    )
    discount_percent = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='折扣百分比',
        help_text='例如 5 表示减免 5%',
    )
    category = models.ForeignKey(
        'content.Category', null=True, blank=True, on_delete=models.CASCADE,
        related_name='discount_breaks', verbose_name='适用品类',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.CASCADE,
        related_name='discount_breaks', verbose_name='适用客户',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '折扣档'
        verbose_name_plural = '折扣档'
        ordering = ['schema_id', 'seq', 'min_qty']

    def __str__(self):
        return f'{self.schema.code} #{self.seq} {self.discount_percent}%'

    def clean(self):
        if self.discount_percent is not None and not (Decimal('0') <= self.discount_percent <= Decimal('100')):
            raise ValidationError({'discount_percent': '折扣百分比必须在 0–100 之间'})
        if self.max_qty is not None and self.max_qty < self.min_qty:
            raise ValidationError({'max_qty': '结束数量不能小于起始数量'})
