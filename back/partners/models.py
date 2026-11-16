from django.db import models


class BusinessPartner(models.Model):
    """往来单位主数据（D18）：供应商/客户/既供又客。

    商城 C 端买家不入表（订单 partner 留空）；应收应付、采购单挂本表。
    编码统一经 D20 取号服务生成（biz_type=partner）。
    """

    class Type(models.TextChoices):
        SUPPLIER = 'supplier', '供应商'
        CUSTOMER = 'customer', '客户'
        BOTH = 'both', '既供又客'
        # M3-6 销售员佣金：销售员作为佣金往来单位（不出现在采购/销售对方选择中）
        EMPLOYEE = 'employee', '员工/销售员'

    type = models.CharField(max_length=20, choices=Type.choices, default=Type.SUPPLIER, verbose_name='类型')
    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='编码')
    name = models.CharField(max_length=100, verbose_name='名称')
    tax_no = models.CharField(max_length=50, blank=True, default='', verbose_name='税号')
    contact_person = models.CharField(max_length=50, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=30, blank=True, default='', verbose_name='联系电话')
    address = models.CharField(max_length=300, blank=True, default='', verbose_name='地址')
    credit_days = models.PositiveIntegerField(default=30, verbose_name='账期(天)')
    bank_name = models.CharField(max_length=100, blank=True, default='', verbose_name='开户行')
    bank_account = models.CharField(max_length=50, blank=True, default='', verbose_name='银行账号')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '往来单位'
        verbose_name_plural = '往来单位'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}（{self.get_type_display()}）'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('partner')
        super().save(*args, **kwargs)
