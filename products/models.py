from django.db import models
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from content.models import ContentBase, Category, Tag, MediaFile

class Product(ContentBase):
    """
    产品/服务模型
    """
    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='products', null=True, blank=True,
        verbose_name='所属商户'
    )
    categories = models.ManyToManyField(Category, blank=True, verbose_name='分类')
    tags = models.ManyToManyField(Tag, blank=True, verbose_name='标签')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='价格')
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='原价')
    stock = models.PositiveIntegerField(default=0, verbose_name='库存')
    sku = models.CharField(max_length=100, verbose_name='SKU')
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='重量（kg）')
    dimensions = models.CharField(max_length=100, null=True, blank=True, verbose_name='尺寸')
    is_featured = models.BooleanField(default=False, verbose_name='是否推荐')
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
    inventory_deduct_at = models.CharField('库存扣减时机', max_length=20, default='create', choices=[('create', '下单扣减'), ('pay', '付款扣减')], help_text='下单时或付款时扣减库存')

    # P5 扩展字段
    min_order_quantity = models.PositiveIntegerField('起购数量', default=1, help_text='最少购买数量')
    max_purchase_quantity = models.PositiveIntegerField('限购数量', default=0, help_text='0表示不限购')

    class Meta:
        app_label = 'products'
        verbose_name = '产品'
        verbose_name_plural = '产品'
        ordering = ['-is_featured', '-created_at']
        unique_together = ['merchant', 'sku']

    def __str__(self):
        merchant_str = f' [{self.merchant.name}]' if self.merchant else ''
        return f'{self.title}{merchant_str} - ¥{self.price}'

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


class GoodsSpecBase(models.Model):
    """SKU规格组合（具体SKU）"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='skus', verbose_name='商品')
    coding = models.CharField(max_length=50, blank=True, verbose_name='SKU编码')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='价格')
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='原价')
    inventory = models.PositiveIntegerField(default=0, verbose_name='库存')
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='重量(kg)')
    barcode = models.CharField(max_length=50, blank=True, verbose_name='条形码')
    specs = models.ManyToManyField(GoodsSpecValue, verbose_name='规格值组合')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'SKU规格'
        verbose_name_plural = 'SKU规格'
        ordering = ['-created_at']

    def __str__(self):
        spec_names = ' / '.join([v.name for v in self.specs.all()[:3]])
        return f'{self.product.title} - {spec_names} - ¥{self.price}'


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