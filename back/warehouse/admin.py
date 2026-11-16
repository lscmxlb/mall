from django.contrib import admin

from .models import (
    AttributeSet, AttributeSetInstance, Locator, Lot, LotControl, SerialControl,
    StockMovement, Warehouse, WarehouseGoods,
)


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'type', 'is_active', 'is_default']
    list_filter = ['is_active', 'is_default', 'type']
    search_fields = ['name', 'code']


@admin.register(Locator)
class LocatorAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'code', 'name', 'is_default', 'is_active']
    list_filter = ['warehouse', 'is_default', 'is_active']
    search_fields = ['code', 'name']


@admin.register(Lot)
class LotAdmin(admin.ModelAdmin):
    list_display = ['sku', 'code', 'produced_at', 'expiry_date', 'status']
    list_filter = ['status']
    search_fields = ['code', 'sku__code']


@admin.register(LotControl)
class LotControlAdmin(admin.ModelAdmin):
    list_display = ['product', 'prefix', 'next_seq', 'is_active']


@admin.register(SerialControl)
class SerialControlAdmin(admin.ModelAdmin):
    list_display = ['product', 'prefix', 'next_seq', 'is_active']


@admin.register(AttributeSet)
class AttributeSetAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'is_active']


@admin.register(AttributeSetInstance)
class AttributeSetInstanceAdmin(admin.ModelAdmin):
    list_display = ['code', 'sku', 'attribute_set', 'description']
    search_fields = ['code', 'description']


@admin.register(WarehouseGoods)
class WarehouseGoodsAdmin(admin.ModelAdmin):
    list_display = [
        'warehouse', 'locator', 'product', 'sku', 'lot',
        'quantity', 'locked_quantity', 'min_quantity',
    ]
    list_filter = ['warehouse', 'locator']
    search_fields = ['product__title', 'sku__code', 'lot__code']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = [
        'created_at', 'sku', 'warehouse', 'locator', 'lot', 'serial_no',
        'biz_type', 'quantity', 'locked_quantity', 'biz_ref', 'operator',
    ]
    list_filter = ['biz_type', 'warehouse']
    search_fields = ['sku__code', 'biz_ref', 'lot__code', 'serial_no']
    date_hierarchy = 'created_at'
