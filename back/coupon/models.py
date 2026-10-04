from django.db import models
from django.conf import settings


class Coupon(models.Model):
    """优惠券"""
    TYPE_CHOICES = [
        ('discount', '满减券'),
        ('percentage', '折扣券'),
        ('free_shipping', '包邮券'),
    ]
    STATUS_CHOICES = [
        ('active', '启用'),
        ('inactive', '停用'),
        ('expired', '已过期'),
    ]

    name = models.CharField('优惠券名称', max_length=100)
    code = models.CharField('优惠券码', max_length=50, unique=True)
    type = models.CharField('类型', max_length=20, choices=TYPE_CHOICES, default='discount')
    value = models.DecimalField('优惠值', max_digits=10, decimal_places=2, help_text='满减金额/折扣比例(0-1)')
    min_order_amount = models.DecimalField('最低订单金额', max_digits=10, decimal_places=2, default=0, help_text='使用门槛')
    max_discount = models.DecimalField('最大优惠金额', max_digits=10, decimal_places=2, null=True, blank=True, help_text='折扣券上限')
    total_count = models.IntegerField('发行总量', default=0, help_text='0表示不限制')
    used_count = models.IntegerField('已使用数', default=0)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='active')
    start_at = models.DateTimeField('生效时间')
    end_at = models.DateTimeField('失效时间')
    description = models.TextField('使用说明', blank=True, default='')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '优惠券'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.code})'


class CouponUser(models.Model):
    """用户优惠券"""
    STATUS_CHOICES = [
        ('unused', '未使用'),
        ('used', '已使用'),
        ('expired', '已过期'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coupons', verbose_name='用户')
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='user_coupons', verbose_name='优惠券')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='unused')
    order = models.ForeignKey('orders.Order', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='使用订单')
    used_at = models.DateTimeField('使用时间', null=True, blank=True)
    created_at = models.DateTimeField('领取时间', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '用户优惠券'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user.username} - {self.coupon.name}'


class CouponUsageLog(models.Model):
    """优惠券使用日志"""
    coupon_user = models.ForeignKey(CouponUser, on_delete=models.CASCADE, related_name='usage_logs', verbose_name='用户优惠券')
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, verbose_name='订单')
    amount = models.DecimalField('抵扣金额', max_digits=10, decimal_places=2)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '优惠券使用日志'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.coupon_user} - 订单#{self.order.id} - ¥{self.amount}'
