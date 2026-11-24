from django.db import models
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from content.models import ContentBase, Category, Tag, MediaFile

class Product(ContentBase):
    """
    产品/物料主数据（SPU 层，§7.1）：价格、库存、成本挂 SKU（见 Sku）。
    """
    MATERIAL_TYPE_CHOICES = [
        ('raw', '原材料'),
        ('semi', '半成品'),
        ('finished', '成品'),
    ]

    categories = models.ManyToManyField(Category, blank=True, verbose_name='分类')
    tags = models.ManyToManyField(Tag, blank=True, verbose_name='标签')
    material_type = models.CharField(
        max_length=20, choices=MATERIAL_TYPE_CHOICES, default='finished',
        verbose_name='物料类型', help_text='原材料/半成品/成品（§7.1 物料主数据）',
    )
    tax_rate = models.ForeignKey(
        'finance.Tax', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='products', verbose_name='适用税率',
        help_text='D22 商品级税率覆盖：留空按纳税人身份默认税率；同一 SPU 全部 SKU 同一税率',
    )
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='products', verbose_name='计量单位',
        help_text='库存/过账基本单位；单据行可录入其他单位并按换算折算到该单位',
    )
    # M2 库存维度与负库存策略（商品级）
    allow_negative_stock = models.BooleanField(
        default=False, verbose_name='允许负库存',
        help_text='开启后该商品出库可低于在库数量；默认关闭（严格拦截）',
    )
    track_lot = models.BooleanField(
        default=False, verbose_name='启用批次管理',
        help_text='开启后该商品出入库必须指定批次',
    )
    track_serial = models.BooleanField(
        default=False, verbose_name='启用序列号管理',
        help_text='开启后按单件序列号追踪出入库',
    )
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='重量（kg）')
    dimensions = models.CharField(max_length=100, null=True, blank=True, verbose_name='尺寸')
    featured_image = models.ForeignKey(
        MediaFile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        verbose_name='特色图片'
    )

    # 本地生活扩展
    service_area = models.JSONField(default=dict, blank=True, verbose_name='服务区域')
    appointment_required = models.BooleanField(default=False, verbose_name='需要预约')
    valid_days = models.PositiveIntegerField(default=0, null=True, blank=True, verbose_name='有效天数')
    is_combo = models.BooleanField(default=False, verbose_name='是否套餐')
    has_specs = models.BooleanField(default=False, verbose_name='是否启用多规格')

    # P4 扩展字段
    video_url = models.URLField('视频URL', blank=True, default='')
    share_image_url = models.URLField('分享图URL', blank=True, default='')
    origin = models.CharField('产地', max_length=100, blank=True, default='')
    manufacturer = models.CharField('生产厂家', max_length=200, blank=True, default='')
    approval_number = models.CharField('批准文号', max_length=100, blank=True, default='')
    batch_number = models.CharField('批号', max_length=100, blank=True, default='')

    # 商品详情增强：自定义参数（[{name, value}]）与服务保障标签
    params = models.JSONField(
        '商品参数', default=list, blank=True,
        help_text='[{name, value}]，最多 30 条',
    )
    service_tags = models.JSONField(
        '服务保障', default=list, blank=True,
        help_text='标签文本列表，最多 8 个',
    )

    # P5 扩展字段
    min_order_quantity = models.PositiveIntegerField('起购数量', default=1, help_text='最少购买数量')
    max_purchase_quantity = models.PositiveIntegerField('限购数量', default=0, help_text='0表示不限购')
    visible_group = models.ForeignKey(
        'users.CustomerGroup', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='visible_products', verbose_name='可见客户分组',
        help_text='空表示普通客户可见；政企商品请选择对应政企分组',
    )

    class Meta:
        app_label = 'products'
        verbose_name = '产品/物料'
        verbose_name_plural = '产品/物料'
        ordering = ['-created_at']

    def __str__(self):
        listing = getattr(self, 'mall_listing', None)
        merchant_str = f' [{listing.merchant.name}]' if listing and listing.merchant else ''
        return f'{self.title}{merchant_str}'

    @property
    def min_price(self):
        """SPU 起价（最低有效 SKU 价格），无 SKU 时为 0。"""
        from decimal import Decimal
        from django.db.models import Min
        price = self.skus.filter(is_active=True).aggregate(m=Min('price'))['m']
        if price is None:
            return Decimal('0')
        return price.quantize(Decimal('0.01'))

class ProductImage(models.Model):
    """
    产品图片模型
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='产品')
    image = models.ForeignKey(MediaFile, on_delete=models.CASCADE, verbose_name='图片')
    is_primary = models.BooleanField(default=False, verbose_name='是否主图')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')

    class Meta:
        verbose_name = '产品图片'
        verbose_name_plural = '产品图片'
        ordering = ['sort_order']

    def __str__(self):
        return f'{self.product.title} - {self.image.title}'


class GoodsSpecType(models.Model):
    """商品规格类型（如颜色、尺码）"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='spec_types', verbose_name='商品')
    name = models.CharField(max_length=50, verbose_name='规格名称')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '规格类型'
        verbose_name_plural = '规格类型'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.product.title} - {self.name}'


class GoodsSpecValue(models.Model):
    """规格值（如红色、XL）"""
    spec_type = models.ForeignKey(GoodsSpecType, on_delete=models.CASCADE, related_name='values', verbose_name='规格类型')
    name = models.CharField(max_length=50, verbose_name='规格值')
    sort_order = models.IntegerField(default=0, verbose_name='排序')

    class Meta:
        verbose_name = '规格值'
        verbose_name_plural = '规格值'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.spec_type.name}: {self.name}'


class Sku(models.Model):
    """SKU（档案最小单位，D2/§7.1）：价格、成本挂 SKU；库存见 warehouse.WarehouseGoods/StockMovement。"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='skus', verbose_name='商品')
    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='SKU编码')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='价格')
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='原价')
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='成本价')
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='重量(kg)')
    barcode = models.CharField(max_length=50, blank=True, verbose_name='条形码')
    specs = models.ManyToManyField(GoodsSpecValue, blank=True, verbose_name='规格值组合')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'SKU'
        verbose_name_plural = 'SKU'
        ordering = ['-created_at']

    def __str__(self):
        spec_names = ' / '.join([v.name for v in self.specs.all()[:3]])
        return f'{self.product.title} - {spec_names or "默认"} - ¥{self.price}'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('sku')
        super().save(*args, **kwargs)


class SpecTemplate(models.Model):
    """规格模板（一键导入常用规格）"""
    name = models.CharField(max_length=100, verbose_name='模板名称')
    spec_type_name = models.CharField(max_length=50, verbose_name='规格类型名称')
    spec_values = models.TextField(verbose_name='规格值列表（每行一个）')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '规格模板'
        verbose_name_plural = '规格模板'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name


class ParamsTemplate(models.Model):
    """参数模板（商品详情参数模板）"""
    name = models.CharField(max_length=100, verbose_name='模板名称')
    params = models.JSONField(default=list, verbose_name='参数列表（[{name, required}, ...]）')
    category = models.ForeignKey(
        'content.Category', on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='适用分类'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '参数模板'
        verbose_name_plural = '参数模板'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class GoodsFavor(models.Model):
    """商品收藏记录"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favors',
        verbose_name='用户'
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='favorited_by',
        verbose_name='商品'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='收藏时间')

    class Meta:
        verbose_name = '商品收藏'
        verbose_name_plural = '商品收藏'
        unique_together = [['user', 'product']]
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f'{self.user.username} 收藏 {self.product.title}'