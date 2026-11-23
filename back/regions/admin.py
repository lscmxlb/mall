from django.contrib import admin

from .models import Region, RegionProduct, RegionStore


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_default', 'default_store', 'split_open', 'status')
    list_filter = ('is_default', 'split_open', 'status')
    search_fields = ('name', 'code', 'ysepay_merc_id')


@admin.register(RegionStore)
class RegionStoreAdmin(admin.ModelAdmin):
    list_display = ('region', 'store', 'is_default', 'status')
    list_filter = ('region', 'status')
    search_fields = ('region__name', 'store__name')


@admin.register(RegionProduct)
class RegionProductAdmin(admin.ModelAdmin):
    list_display = ('region', 'product', 'is_available', 'price_override')
    list_filter = ('region', 'is_available')
    search_fields = ('region__name', 'product__title')