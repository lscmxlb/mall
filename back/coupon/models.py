from django.db import models
from django.conf import settings


class Coupon(models.Model):
    """优惠券"""
    TYPE_CHOICES = [
        ('discount', '满减券'),
        ('percentage', '折扣券'),
        ('free_shipping', '包邮券'),
        ('gift_buckets', '赠桶券'),
        ('new_user', '新人券'),
        ('share', '分享券'),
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
    customer_group = models.ForeignKey(
        'users.CustomerGroup', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='coupons', verbose_name='限定客户分组',
        help_text='空表示全部客户；设置后仅该分组可领取/使用',
    )
    gift_buckets = models.PositiveIntegerField('赠桶数', default=0, help_text='赠桶券核销时发放的水票桶数')
    gift_product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='gift_coupons', verbose_name='赠桶商品',
    )
    share_enabled = models.BooleanField('允许分享', default=False)
    share_reward_points = models.PositiveIntegerField('分享奖励积分', default=0)
    claim_limit = models.PositiveIntegerField('每人限领', default=1)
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
    is_locked = models.BooleanField('未解锁', default=False, help_text='券链后续槽位需前一张使用后解锁')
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


class CouponChain(models.Model):
    """新人券链：按客户分组发放，按槽位顺序解锁。"""

    name = models.CharField('券链名称', max_length=100)
    code = models.CharField('券链编码', max_length=50, unique=True)
    customer_group = models.ForeignKey(
        'users.CustomerGroup', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='coupon_chains', verbose_name='适用客户分组',
        help_text='空表示普通客户；政企分组应配置专属券链',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='coupon_chains', verbose_name='默认跳转商品',
    )
    status = models.BooleanField('是否启用', default=True)
    remark = models.CharField('备注', max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('id',)
        verbose_name = '新人券链'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class CouponChainSlot(models.Model):
    chain = models.ForeignKey(CouponChain, on_delete=models.CASCADE, related_name='slots', verbose_name='券链')
    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name='chain_slots', verbose_name='优惠券')
    sort = models.PositiveIntegerField('顺序', default=1)
    unlock_after_use = models.BooleanField('使用后解锁下一张', default=True)

    class Meta:
        ordering = ('chain', 'sort', 'id')
        constraints = [
            models.UniqueConstraint(fields=['chain', 'coupon'], name='uk_chain_coupon'),
        ]
        verbose_name = '券链槽位'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.chain_id}-{self.sort}-{self.coupon_id}'


class CouponShare(models.Model):
    """用户券分享：分享码被领取后生成新的用户券。"""

    coupon_user = models.ForeignKey(
        CouponUser, on_delete=models.CASCADE, related_name='shares', verbose_name='分享券',
    )
    code = models.CharField('分享码', max_length=32, unique=True)
    claimed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='claimed_coupon_shares', verbose_name='领取人',
    )
    claimed_at = models.DateTimeField('领取时间', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-id',)
        verbose_name = '优惠券分享'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.code
