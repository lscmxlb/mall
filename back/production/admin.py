from django.contrib import admin

from .models import (
    Bom,
    BomItem,
    ProductionOrder,
    ProductionOrderCost,
    ProductionOrderLine,
    ProductionOrderLog,
)


class BomItemInline(admin.TabularInline):
    model = BomItem
    extra = 0


@admin.register(Bom)
class BomAdmin(admin.ModelAdmin):
    list_display = ['code', 'sku', 'version', 'status', 'activated_at', 'created_at']
    list_filter = ['status']
    search_fields = ['code', 'sku__code', 'sku__product__title']
    list_select_related = ['sku']
    inlines = [BomItemInline]


class ProductionOrderLineInline(admin.TabularInline):
    model = ProductionOrderLine
    extra = 0


class ProductionOrderCostInline(admin.TabularInline):
    model = ProductionOrderCost
    extra = 0


@admin.register(ProductionOrder)
class ProductionOrderAdmin(admin.ModelAdmin):
    list_display = ['code', 'sku', 'quantity', 'produced_quantity', 'waste_quantity',
                    'status', 'warehouse', 'order_date', 'created_at']
    list_filter = ['status']
    search_fields = ['code', 'sku__code', 'sku__product__title']
    list_select_related = ['sku', 'warehouse']
    inlines = [ProductionOrderLineInline, ProductionOrderCostInline]


@admin.register(ProductionOrderLog)
class ProductionOrderLogAdmin(admin.ModelAdmin):
    list_display = ['order', 'action', 'user', 'created_at']
    list_select_related = ['order', 'user']
