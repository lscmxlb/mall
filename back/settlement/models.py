"""结算与抽佣（P4-4/D8）：类目抽佣规则 + 结算台账 + 结算单。

费率解析优先级（services.resolve_rate）：
商家级覆盖（Merchant.commission_rate）→ 商品类目沿 parent 链命中启用规则 → 默认规则（category 空）→ 0。
台账（SettlementEntry）在订单履约单元流转 delivered/refunded 时留痕（orders.services 钩子，幂等），
结算单按「入驻商 + 周期」聚合未结算台账生成（services.generate_settlement）。
"""
from django.conf import settings
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import ShadowDocStatusMixin


class CommissionRule(models.Model):
    """类目抽佣规则：category 为空 = 全局默认规则（同类目仅允许一条，服务层校验）。"""

    name = models.CharField(max_length=100, verbose_name='规则名称')
    category = models.ForeignKey(
        'content.Category', null=True, blank=True, on_delete=models.CASCADE,
        related_name='commission_rules', verbose_name='商品类目（空=默认规则）',
    )
    rate = models.DecimalField(max_digits=5, decimal_places=4, verbose_name='抽佣比例（0.05=5%）')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '抽佣规则'
        verbose_name_plural = '抽佣规则'
        ordering = ['category_id', 'id']

    def __str__(self):
        target = self.category.name if self.category else '默认'
        return f'{self.name}（{target} {self.rate * 100}%）'


class Settlement(ShadowDocStatusMixin, models.Model):
    """结算单：按入驻商 + 周期聚合台账。

    金额口径：settlement_amount = total_sales - platform_commission - refund_amount
    （等价于 Σ台账金额 - Σ台账佣金净额，退款负向冲销滚入其发生期）。
    """

    STATUS_CHOICES = [
        ('pending', '待确认'),
        ('confirmed', '已确认'),
        ('paid', '已打款'),
    ]

    # doc_status 影子映射（D26）：旧 status 仍是唯一事实源
    DOC_STATUS_MAP = {
        'pending': DocStatus.DRAFTED,
        'confirmed': DocStatus.IN_PROGRESS,
        'paid': DocStatus.COMPLETED,
    }

    number = models.CharField(max_length=50, unique=True, verbose_name='结算单号')
    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='settlements', verbose_name='入驻商',
    )
    period_start = models.DateField(verbose_name='结算周期起始')
    period_end = models.DateField(verbose_name='结算周期结束')
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='总销售额')
    platform_commission = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='平台抽佣（净额）')
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='退款金额')
    settlement_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        verbose_name='实际结算金额（= 销售额 - 抽佣 - 退款）',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='打款时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_settlements', verbose_name='创建人',
    )
    notes = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '结算单'
        verbose_name_plural = '结算单'
        ordering = ['-period_end', '-id']
        unique_together = ['merchant', 'period_start', 'period_end']

    def __str__(self):
        return f'{self.number} {self.merchant.name} {self.period_start}~{self.period_end}'


class SettlementEntry(models.Model):
    """结算台账：履约单元的销售/退款留痕（金额与佣金均有符号）。

    sale → amount=+实付、commission=+佣金；refund → amount=-实付、commission=-佣金冲销。
    settlement 为空 = 未结算（滚入下一期）；退款发生时若原销售台账不存在（未送达即退款）则不记账。
    """

    TYPE_CHOICES = [
        ('sale', '销售'),
        ('refund', '退款冲销'),
    ]

    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='settlement_entries', verbose_name='入驻商',
    )
    order = models.ForeignKey(
        'orders.Order', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='settlement_entries', verbose_name='订单',
    )
    order_number = models.CharField(max_length=50, verbose_name='订单号快照')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='类型')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额（有符号）')
    commission = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='平台佣金（有符号）')
    rate_snapshot = models.DecimalField(max_digits=5, decimal_places=4, default=0, verbose_name='费率快照')
    description = models.CharField(max_length=200, blank=True, verbose_name='描述')
    settlement = models.ForeignKey(
        Settlement, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='entries', verbose_name='结算单',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='记账时间')

    class Meta:
        verbose_name = '结算台账'
        verbose_name_plural = '结算台账'
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(fields=['order', 'type'], name='uniq_settlement_entry_order_type'),
        ]
        indexes = [
            models.Index(fields=['merchant', '-created_at']),
            models.Index(fields=['type', '-created_at']),
        ]

    def __str__(self):
        return f'{self.order_number} {self.get_type_display()} {self.amount}'
