from django.contrib import admin

from .models import BusinessPartner


@admin.register(BusinessPartner)
class BusinessPartnerAdmin(admin.ModelAdmin):
    list_display = [
        'code', 'name', 'type', 'contact_person', 'phone',
        'credit_days', 'is_active', 'created_at',
    ]
    list_filter = ['type', 'is_active']
    search_fields = ['name', 'code', 'contact_person', 'phone', 'tax_no']
