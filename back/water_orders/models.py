from decimal import Decimal

from django.conf import settings
from django.db import models


class WaterOrderDetail(models.Model):
    DELIVERY_TYPE_CHOICES = [(1, '自提'), (2, '配送上门')]

    order = models.OneToOneField(
        'orders.Order', on_delete=models.CASCADE,
        related_name='water_detail', verbose_name='商城订单',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_order_details', verbose_name='履约门店',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_order_details', verbose_name='水商品',
    )
    delivery_type = models.SmallIntegerField(choices=DELIVERY_TYPE_CHOICES, default=2, verbose_name='履约方式')
    total_buckets = models.PositiveIntegerField(default=0, verbose_name='配送桶数')
    prepaid_buckets = models.PositiveIntegerField(default=0, verbose_name='预付配送资格桶数')
    deposit_count = models.PositiveIntegerField(default=0, verbose_name='押金桶数')
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='押金金额')
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='配送费')

    address_name = models.CharField(max_length=64, blank=True, default='', verbose_name='收货人')
    address_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='收货电话')
    province = models.CharField(max_length=32, blank=True, default='', verbose_name='省')
    city = models.CharField(max_length=32, blank=True, default='', verbose_name='市')
    district = models.CharField(max_length=32, blank=True, default='', verbose_name='区')
    address_detail = models.CharField(max_length=255, blank=True, default='', verbose_name='详细地址')
    lat = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name='纬度')
    lng = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name='经度')
    floor = models.PositiveSmallIntegerField(default=1, verbose_name='楼层')
    has_elevator = models.BooleanField(default=True, verbose_name='有电梯')
    pay_type = models.SmallIntegerField(default=1, verbose_name='支付方式')

    stored_card_face = models.ForeignKey(
        'stored_card.StoredCardFace', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_order_details', verbose_name='购卡面额档',
    )
    delivery_order = models.OneToOneField(
        'water_delivery.DeliveryOrder', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_detail', verbose_name='生成的配送单',
    )
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='created_water_order_details', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '水业务订单明细'
        verbose_name_plural = verbose_name
        ordering = ('-id',)

    def __str__(self):
        return f'{self.order.order_number} {self.total_buckets}桶'

    @property
    def deposit_total(self):
        return (self.deposit_amount or Decimal('0')) + (self.delivery_fee or Decimal('0'))