from django.contrib import admin

from .models import StockMovement, Warehouse, WarehouseGoods


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'type', 'is_active', 'is_default']
    list_filter = ['is_active', 'is_default', 'type']
    search_fields = ['name', 'code']


@admin.register(WarehouseGoods)
class WarehouseGoodsAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'product', 'sku', 'quantity', 'locked_quantity', 'min_quantity']
    list_filter = ['warehouse']
    search_fields = ['product__title', 'sku__code']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'sku', 'warehouse', 'biz_type', 'quantity', 'locked_quantity', 'biz_ref', 'operator']
    list_filter = ['biz_type', 'warehouse']
    search_fields = ['sku__code', 'biz_ref']
    date_hierarchy = 'created_at'
