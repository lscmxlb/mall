from django.contrib import admin

from .models import (
    AttributeSet, AttributeSetInstance, Cost, CostDetail, CostElement, CostQueue, CostType,
    InOut, InOutConfirm, InOutLine, Inventory, InventoryLine, Locator, Lot, LotControl,
    Movement, MovementConfirm, MovementLine, Replenish, ReplenishSuggestion, SerialControl,
    StockMovement, Warehouse, WarehouseAcct, WarehouseGoods,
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


@admin.register(InOut)
class InOutAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'io_type', 'doc_date', 'warehouse', 'doc_status', 'posted']
    list_filter = ['io_type', 'doc_status', 'posted', 'warehouse']
    search_fields = ['doc_no', 'source_doc']
    date_hierarchy = 'doc_date'


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'doc_date', 'warehouse', 'doc_status', 'posted']
    list_filter = ['doc_status', 'posted', 'warehouse']
    search_fields = ['doc_no']


@admin.register(Movement)
class MovementAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'doc_date', 'from_warehouse', 'to_warehouse', 'doc_status', 'posted']
    list_filter = ['doc_status', 'posted']
    search_fields = ['doc_no']


admin.site.register(InOutLine)
admin.site.register(InventoryLine)
admin.site.register(MovementLine)
admin.site.register(InOutConfirm)
admin.site.register(MovementConfirm)


@admin.register(Cost)
class CostAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'sku', 'lot', 'method', 'quantity', 'unit_cost', 'total_value']
    list_filter = ['warehouse', 'method']
    search_fields = ['sku__code']


@admin.register(CostDetail)
class CostDetailAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'cost', 'direction', 'quantity', 'unit_cost', 'amount']
    list_filter = ['direction']


admin.site.register(CostQueue)
admin.site.register(CostType)
admin.site.register(CostElement)
admin.site.register(WarehouseAcct)


@admin.register(Replenish)
class ReplenishAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'sku', 'min_qty', 'max_qty', 'safety_qty', 'reorder_point', 'is_active']
    list_filter = ['warehouse', 'is_active']


@admin.register(ReplenishSuggestion)
class ReplenishSuggestionAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'sku', 'on_hand', 'in_transit', 'suggested_qty', 'status', 'created_at']
    list_filter = ['warehouse', 'status']
