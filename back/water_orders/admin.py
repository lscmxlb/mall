from django.contrib import admin

from .models import WaterOrderDetail


@admin.register(WaterOrderDetail)
class WaterOrderDetailAdmin(admin.ModelAdmin):
    list_display = (
        'order', 'delivery_type', 'total_buckets', 'store', 'product',
        'deposit_count', 'stored_card_face', 'delivery_order', 'created_at',
    )
    list_filter = ('delivery_type', 'store')
    search_fields = ('order__order_number', 'address_phone', 'address_name')
    raw_id_fields = ('order', 'store', 'product', 'stored_card_face', 'delivery_order', 'created_by')