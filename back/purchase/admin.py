from django.contrib import admin

from .models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderLog


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 0
    readonly_fields = ['received_quantity']


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ['code', 'partner', 'warehouse', 'status', 'total_amount', 'order_date']
    list_filter = ['status']
    search_fields = ['code', 'partner__name']
    list_select_related = ['partner', 'warehouse']
    inlines = [PurchaseOrderItemInline]


@admin.register(PurchaseOrderLog)
class PurchaseOrderLogAdmin(admin.ModelAdmin):
    list_display = ['order', 'action', 'user', 'created_at']
    list_select_related = ['order', 'user']
