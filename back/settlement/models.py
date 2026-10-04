from django.db import models
from django.conf import settings


class CommissionRule(models.Model):
    """抽佣规则"""
    name = models.CharField(max_length=100, verbose_name='规则名称')
    category = models.ForeignKey(
        'merchants.MerchantCategory', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='commission_rules', verbose_name='适用类目'
    )
    rate = models.DecimalField(
        max_digits=5, decimal_places=4,
        verbose_name='抽佣比例（如0.05=5%）'
    )
    min_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name='最低抽佣金额'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    effective_from = models.DateField(null=True, blank=True, verbose_name='生效日期')
    effective_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '抽佣规则'
        verbose_name_plural = '抽佣规则'
        ordering = ['-is_active', 'effective_from']

    def __str__(self):
        cat_name = self.category.name if self.category else '全局'
        return f'{self.name} - {cat_name} ({self.rate*100}%)'


class Settlement(models.Model):
    """结算单"""
    STATUS_CHOICES = [
        ('pending', '待确认'),
        ('confirmed', '已确认'),
        ('paid', '已打款'),
        ('disputed', '有争议'),
    ]

    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='settlements', verbose_name='商户'
    )
    period_start = models.DateField(verbose_name='结算周期起始')
    period_end = models.DateField(verbose_name='结算周期结束')
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总销售额')
    platform_commission = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='平台抽佣')
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='退款金额')
    settlement_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        verbose_name='实际结算金额（= 销售额 - 抽佣 - 退款）'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='打款时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='created_settlements', verbose_name='创建人'
    )
    notes = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '结算单'
        verbose_name_plural = '结算单'
        ordering = ['-period_end']
        unique_together = ['merchant', 'period_start', 'period_end']

    def __str__(self):
        return f'{self.merchant.name} - {self.period_start}~{self.period_end} - ¥{self.settlement_amount}'


class Transaction(models.Model):
    """交易流水"""
    TYPE_CHOICES = [
        ('income', '收入'),
        ('commission', '抽佣'),
        ('refund', '退款'),
        ('payout', '打款'),
    ]

    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='transactions', verbose_name='商户'
    )
    order = models.ForeignKey(
        'orders.Order', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='transactions', verbose_name='关联订单'
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='类型')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    balance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        verbose_name='操作后余额'
    )
    description = models.CharField(max_length=200, blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '交易流水'
        verbose_name_plural = '交易流水'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['merchant', '-created_at']),
            models.Index(fields=['type', '-created_at']),
        ]

    def __str__(self):
        return f'{self.merchant.name} - {self.get_type_display()} - ¥{self.amount}'
