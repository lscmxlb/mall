from django.db import models


class Store(models.Model):
    """门店管理（到店自提/线下门店）"""
    STATUS_CHOICES = [
        ('open', '营业中'),
        ('closed', '已停业'),
        ('maintenance', '装修中'),
    ]

    name = models.CharField(max_length=200, verbose_name='门店名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='门店编码')
    phone = models.CharField(max_length=20, verbose_name='联系电话')
    province = models.CharField(max_length=50, verbose_name='省份')
    city = models.CharField(max_length=50, verbose_name='城市')
    district = models.CharField(max_length=50, verbose_name='区县')
    address = models.CharField(max_length=300, verbose_name='详细地址')
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='经度')
    business_hours = models.CharField(max_length=200, default='09:00-21:00', verbose_name='营业时间')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open', verbose_name='营业状态')
    manager = models.CharField(max_length=100, blank=True, verbose_name='店长')
    is_pickup_point = models.BooleanField(default=True, verbose_name='是否支持自提')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '门店'
        verbose_name_plural = '门店'
        ordering = ['-id']

    def __str__(self):
        return f'{self.name} ({self.code})'
