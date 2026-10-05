from django.conf import settings
from django.db import models


class Bom(models.Model):
    """物料清单（D24）：目标 SKU × 版本 × 状态。

    多层 BOM：BomItem 子件本身可以再挂 BOM（半成品），展开时逐层递归；
    同一 SKU 同时最多一个启用（active）版本，激活新版本时旧版本自动归档。
    单号统一经 D20 取号（biz_type=bom，服务层生成）；版本号按 SKU 内自增。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '启用'
        ARCHIVED = 'archived', '已归档'

    code = models.CharField(max_length=50, unique=True, verbose_name='BOM 编号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='boms', verbose_name='目标 SKU',
    )
    version = models.PositiveIntegerField(verbose_name='版本号')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    remark = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='boms_created', verbose_name='创建人',
    )
    activated_at = models.DateTimeField(null=True, blank=True, verbose_name='启用时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '物料清单'
        verbose_name_plural = '物料清单'
        ordering = ['-created_at']
        unique_together = [['sku', 'version']]

    def __str__(self):
        return f'{self.code}（{self.sku.code} v{self.version}）'


class BomItem(models.Model):
    """BOM 子件：单位用量（产出 1 个目标 SKU 所需数量）+ 损耗率（百分数）。"""

    bom = models.ForeignKey(
        Bom, on_delete=models.CASCADE,
        related_name='items', verbose_name='物料清单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='bom_items', verbose_name='子件 SKU',
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=4, verbose_name='单位用量')
    loss_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='损耗率(%)',
        help_text='需求量 = 上层数量 × 单位用量 × (1 + 损耗率/100)',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'BOM 子件'
        verbose_name_plural = 'BOM 子件'
        ordering = ['id']
        unique_together = [['bom', 'sku']]

    def __str__(self):
        return f'{self.bom.code} - {self.sku.code} x {self.quantity}'

    @property
    def effective_quantity(self):
        """含损耗的单耗：quantity × (1 + loss_rate/100)。"""
        return self.quantity * (1 + self.loss_rate / 100)
