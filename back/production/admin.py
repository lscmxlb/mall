from django.contrib import admin

from .models import Bom, BomItem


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
