from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

__all__ = ['UserIntegralLog', 'UserAddress', 'UserPlatform']


class UserIntegralLog(models.Model):
    """用户积分日志"""
    TYPE_CHOICES = [
        ('earn', '获得'),
        ('spend', '消费'),
        ('lock', '锁定'),
        ('unlock', '解锁'),
        ('expire', '过期'),
        ('admin_adjust', '管理员调整'),
    ]

    SOURCE_CHOICES = [
        ('register', '注册奖励'),
        ('signin', '签到奖励'),
        ('order', '订单奖励'),
        ('review', '评价奖励'),
        ('coupon', '优惠券抵扣'),
        ('refund', '退款返还'),
        ('admin', '管理员手动'),
        ('other', '其他'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='integral_logs',
        verbose_name='用户'
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='变动类型')
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='other', verbose_name='来源')
    amount = models.IntegerField(verbose_name='变动数量（正=增加，负=减少）')
    balance = models.IntegerField(verbose_name='变动后余额')
    locked = models.IntegerField(default=0, verbose_name='锁定数量')
    order = models.ForeignKey(
        'orders.Order', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='integral_logs', verbose_name='关联订单'
    )
    reason = models.TextField(blank=True, verbose_name='备注原因')
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='过期时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '积分日志'
        verbose_name_plural = '积分日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['user', 'type']),
        ]

    def __str__(self):
        return f'{self.user.username} {self.get_type_display()} {self.amount:+d} 积分'


class UserAddress(models.Model):
    """用户收货地址"""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='addresses',
        verbose_name='用户'
    )
    name = models.CharField(max_length=100, verbose_name='收货人姓名')
    phone = models.CharField(max_length=20, verbose_name='联系电话')
    province = models.CharField(max_length=50, verbose_name='省份')
    city = models.CharField(max_length=50, verbose_name='城市')
    district = models.CharField(max_length=50, verbose_name='区县')
    detail = models.CharField(max_length=300, verbose_name='详细地址')
    postal_code = models.CharField(max_length=10, blank=True, verbose_name='邮编')
    is_default = models.BooleanField(default=False, verbose_name='是否默认地址')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '收货地址'
        verbose_name_plural = '收货地址'
        ordering = ['-is_default', '-created_at']
        indexes = [
            models.Index(fields=['user', 'is_default']),
        ]

    def __str__(self):
        return f'{self.province}{self.city}{self.district}{self.detail}'

    def save(self, *args, **kwargs):
        if self.is_default:
            UserAddress.objects.filter(user=self.user, is_default=True).exclude(id=self.id).update(is_default=False)
        super().save(*args, **kwargs)


class UserPlatform(models.Model):
    """用户多平台绑定（微信/支付宝/抖音等）"""
    PLATFORM_CHOICES = [
        ('wechat', '微信'),
        ('alipay', '支付宝'),
        ('douyin', '抖音'),
        ('xiaohongshu', '小红书'),
        ('weibo', '微博'),
        ('qq', 'QQ'),
        ('apple', 'Apple'),
        ('google', 'Google'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='platforms',
        verbose_name='用户'
    )
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES, verbose_name='平台')
    openid = models.CharField(max_length=200, verbose_name='平台OpenID')
    unionid = models.CharField(max_length=200, blank=True, verbose_name='UnionID')
    nickname = models.CharField(max_length=100, blank=True, verbose_name='平台昵称')
    avatar = models.CharField(max_length=500, blank=True, verbose_name='平台头像URL')
    extra_data = models.JSONField(default=dict, blank=True, verbose_name='扩展数据')
    is_bound = models.BooleanField(default=True, verbose_name='是否已绑定')
    bound_at = models.DateTimeField(auto_now_add=True, verbose_name='绑定时间')
    unbound_at = models.DateTimeField(null=True, blank=True, verbose_name='解绑时间')

    class Meta:
        verbose_name = '用户平台绑定'
        verbose_name_plural = '用户平台绑定'
        unique_together = [['platform', 'openid']]
        indexes = [
            models.Index(fields=['user', 'platform']),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.get_platform_display()}'
