from django.db import models
from django.conf import settings


class CartItem(models.Model):
    """购物车项"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cart_items', verbose_name='用户')
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, related_name='cart_items', verbose_name='商品')
    sku = models.ForeignKey('products.Sku', on_delete=models.SET_NULL, null=True, blank=True, related_name='cart_items', verbose_name='SKU')
    quantity = models.PositiveIntegerField(default=1, verbose_name='数量')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='添加时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '购物车项'
        verbose_name_plural = '购物车项'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'product', 'sku'], name='unique_user_product_sku'),
        ]

    def __str__(self):
        sku_str = ''
        if self.sku:
            spec_names = [v.name for v in self.sku.specs.all()[:3]]
            sku_str = f' ({", ".join(spec_names)})'
        return f'{self.user.username} - {self.product.title}{sku_str} x{self.quantity}'

    @property
    def subtotal(self):
        return (self.sku.price if self.sku else 0) * self.quantity
