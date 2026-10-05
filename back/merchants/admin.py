from django.contrib import admin

from .models import Merchant


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'status', 'contact_name', 'phone', 'commission_rate', 'created_at']
    list_filter = ['status']
    search_fields = ['code', 'name', 'contact_name', 'phone', 'license_number']
    raw_id_fields = ['owner', 'approved_by', 'logo', 'business_license']
    date_hierarchy = 'created_at'
