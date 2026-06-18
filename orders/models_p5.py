"""P5 models: RefundLog, OrderServiceInfo, GoodsGiveIntegralLog"""
from django.db import models
from django.conf import settings


class RefundLog(models.Model):
    """退款操作日志"""
    refund = models.ForeignKey('orders.Refund', on_delete=models.CASCADE, related_name='operation_logs', verbose_name='退款申请')
    action = models.CharField(max_length=50, verbose_name='操作类型')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='操作人')
    reason = models.TextField(blank=True, verbose_name='操作原因')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')

    class Meta:
        verbose_name = '退款日志'
        verbose_name_plural = '退款日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'退款#{self.refund.id} - {self.action}'


class OrderServiceInfo(models.Model):
    """订单增值服务信息"""
    SERVICE_TYPE_CHOICES = [
        ('warranty', '延保服务'),
        ('insurance', '保险服务'),
        ('gift_wrap', '礼品包装'),
        ('priority', '优先发货'),
    ]

    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='services', verbose_name='订单')
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES, verbose_name='服务类型')
    service_name = models.CharField(max_length=100, verbose_name='服务名称')
    fee = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='服务费用')
    description = models.TextField(blank=True, default='', verbose_name='服务说明')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='添加时间')

    class Meta:
        verbose_name = '增值服务'
        verbose_name_plural = '增值服务'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.order_number} - {self.service_name}'


class GoodsGiveIntegralLog(models.Model):
    """购买赠积分日志"""
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='integral_gifts', verbose_name='订单')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='integral_gifts', verbose_name='用户')
    product = models.ForeignKey('products.Product', on_delete=models.SET_NULL, null=True, verbose_name='商品')
    integral_amount = models.PositiveIntegerField(verbose_name='赠送积分数')
    order_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='订单金额')
    rule = models.CharField(max_length=100, blank=True, default='', verbose_name='赠送规则描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='赠送时间')

    class Meta:
        verbose_name = '赠送积分日志'
        verbose_name_plural = '赠送积分日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} 获得{self.integral_amount}积分 - 订单#{self.order.order_number}'
