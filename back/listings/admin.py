from django.contrib import admin

from .models import MallListing


@admin.register(MallListing)
class MallListingAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'status', 'is_featured', 'sort_order', 'merchant', 'on_sale_at', 'created_at']
    list_filter = ['status', 'is_featured']
    search_fields = ['product__title']
    raw_id_fields = ['product', 'merchant']
