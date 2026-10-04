from django.contrib import admin

from .models import (
    Channel, MallOrder, Order, OrderAftersale, OrderExpress, OrderItem, OrderLog,
    OrderStatusHistory, OrderTraceSource, PayRequestLog, Payment, Refund,
)


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_active', 'sort_order', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('code', 'name')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('sku_code', 'product_name', 'specs_snapshot')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'channel', 'user', 'status', 'final_amount', 'created_at')
    list_filter = ('status', 'channel', 'order_type')
    search_fields = ('order_number',)
    inlines = [OrderItemInline]


@admin.register(MallOrder)
class MallOrderAdmin(admin.ModelAdmin):
    list_display = ('order', 'receiver_name', 'receiver_phone', 'city')
    search_fields = ('order__order_number', 'receiver_name', 'receiver_phone')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'amount', 'payment_method', 'status', 'paid_at')


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'amount', 'status', 'created_at')


@admin.register(OrderAftersale)
class OrderAftersaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'type', 'amount', 'status', 'created_at')


@admin.register(OrderExpress)
class OrderExpressAdmin(admin.ModelAdmin):
    list_display = ('order', 'express', 'tracking_no', 'shipped_at')


admin.site.register(OrderLog)
admin.site.register(OrderStatusHistory)
admin.site.register(OrderTraceSource)
admin.site.register(PayRequestLog)
