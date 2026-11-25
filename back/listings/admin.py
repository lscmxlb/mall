from django.contrib import admin

from .models import DouyinListing, MallListing, WechatChannelsListing, XiaohongshuListing


@admin.register(MallListing)
class MallListingAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'status', 'is_featured', 'sort_order', 'merchant', 'on_sale_at', 'created_at']
    list_filter = ['status', 'is_featured']
    search_fields = ['product__title']
    raw_id_fields = ['product', 'merchant']


@admin.register(DouyinListing)
class DouyinListingAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'status', 'external_id', 'external_status', 'last_synced_at', 'created_at']
    list_filter = ['status']
    search_fields = ['product__title', 'external_id']
    raw_id_fields = ['product']


@admin.register(WechatChannelsListing)
class WechatChannelsListingAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'status', 'external_id', 'external_status', 'last_synced_at', 'created_at']
    list_filter = ['status']
    search_fields = ['product__title', 'external_id']
    raw_id_fields = ['product']


@admin.register(XiaohongshuListing)
class XiaohongshuListingAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'status', 'external_id', 'external_status', 'last_synced_at', 'created_at']
    list_filter = ['status']
    search_fields = ['product__title', 'external_id']
    raw_id_fields = ['product']