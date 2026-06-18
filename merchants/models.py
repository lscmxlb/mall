from django.db import models
from django.conf import settings


class MerchantCategory(models.Model):
    """商户类目（餐饮/美容/家政等）"""
    name = models.CharField(max_length=100, unique=True, verbose_name='类目名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    parent = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='children', verbose_name='父类目'
    )
    icon = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='图标'
    )
    commission_rate = models.DecimalField(
        max_digits=5, decimal_places=4, default=0.05,
        verbose_name='默认抽佣率（如0.05=5%）'
    )
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    description = models.TextField(blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '商户类目'
        verbose_name_plural = '商户类目'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name


class Merchant(models.Model):
    """商户/店铺"""
    STATUS_CHOICES = [
        ('pending', '待审核'),
        ('approved', '已通过'),
        ('suspended', '已暂停'),
        ('rejected', '已拒绝'),
    ]

    name = models.CharField(max_length=200, verbose_name='商户名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    logo = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='merchant_logos', verbose_name='Logo'
    )
    banner = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='merchant_banners', verbose_name='横幅图'
    )
    description = models.TextField(blank=True, verbose_name='简介')
    phone = models.CharField(max_length=50, blank=True, verbose_name='联系电话')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    business_license = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='merchant_licenses', verbose_name='营业执照'
    )
    license_number = models.CharField(max_length=100, blank=True, verbose_name='营业执照号')

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='owned_merchants', verbose_name='主理人'
    )
    category = models.ForeignKey(
        MerchantCategory, on_delete=models.SET_NULL, null=True,
        related_name='merchants', verbose_name='类目'
    )
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0, verbose_name='评分')
    review_count = models.PositiveIntegerField(default=0, verbose_name='评价数')
    order_count = models.PositiveIntegerField(default=0, verbose_name='订单数')
    commission_rate = models.DecimalField(
        max_digits=5, decimal_places=4, default=0.05,
        verbose_name='抽佣率'
    )
    tags = models.ManyToManyField('content.Tag', blank=True, verbose_name='标签')

    # 本地生活字段
    address = models.CharField(max_length=300, blank=True, verbose_name='地址')
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='经度')
    city = models.CharField(max_length=100, blank=True, verbose_name='城市')
    district = models.CharField(max_length=100, blank=True, verbose_name='区县')
    service_radius = models.DecimalField(
        max_digits=6, decimal_places=2, default=5.0, verbose_name='服务半径(km)'
    )
    business_hours = models.JSONField(
        default=dict, blank=True,
        verbose_name='营业时间 {"mon":"09:00-18:00",...}'
    )
    is_delivery = models.BooleanField(default=False, verbose_name='支持配送')
    delivery_fee = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, verbose_name='配送费'
    )
    min_order_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, verbose_name='起送金额'
    )

    # 审核信息
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审核通过时间')
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_merchants', verbose_name='审核人'
    )
    review_comment = models.TextField(blank=True, verbose_name='审核意见')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '商户'
        verbose_name_plural = '商户'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.get_status_display()})'


class MerchantStaff(models.Model):
    """商户员工/子账号"""
    ROLE_CHOICES = [
        ('owner', '店主'),
        ('manager', '店长'),
        ('operator', '运营'),
        ('cashier', '收银'),
    ]

    merchant = models.ForeignKey(
        Merchant, on_delete=models.CASCADE,
        related_name='staff', verbose_name='商户'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='merchant_staff_roles', verbose_name='用户'
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='operator', verbose_name='角色')
    permissions = models.JSONField(default=list, blank=True, verbose_name='权限列表')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '商户员工'
        verbose_name_plural = '商户员工'
        unique_together = ['merchant', 'user']

    def __str__(self):
        return f'{self.user.username} - {self.merchant.name} ({self.get_role_display()})'


class MerchantApplication(models.Model):
    """商户入驻申请"""
    STATUS_CHOICES = [
        ('pending', '待审核'),
        ('approved', '已通过'),
        ('rejected', '已拒绝'),
    ]

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='merchant_applications', verbose_name='申请人'
    )
    merchant_name = models.CharField(max_length=200, verbose_name='申请店名')
    category = models.ForeignKey(
        MerchantCategory, on_delete=models.SET_NULL, null=True,
        verbose_name='申请类目'
    )
    description = models.TextField(blank=True, verbose_name='店铺描述')
    phone = models.CharField(max_length=50, blank=True, verbose_name='联系电话')
    address = models.CharField(max_length=300, blank=True, verbose_name='店铺地址')
    city = models.CharField(max_length=100, blank=True, verbose_name='城市')
    district = models.CharField(max_length=100, blank=True, verbose_name='区县')

    # 资质材料
    business_license = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='application_licenses', verbose_name='营业执照'
    )
    license_number = models.CharField(max_length=100, blank=True, verbose_name='营业执照号')
    id_card_front = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='application_id_front', verbose_name='身份证正面'
    )
    id_card_back = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='application_id_back', verbose_name='身份证反面'
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    review_comment = models.TextField(blank=True, verbose_name='审核意见')

    # 审核通过后创建的商户（如果已关联）
    created_merchant = models.OneToOneField(
        Merchant, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='关联商户'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='审核时间')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_applications', verbose_name='审核人'
    )

    class Meta:
        verbose_name = '入驻申请'
        verbose_name_plural = '入驻申请'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.merchant_name} - {self.applicant.username} ({self.get_status_display()})'
