from django.contrib import admin

from .models import (
    AccountingProfile,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    TaxRate,
)


@admin.register(AccountingProfile)
class AccountingProfileAdmin(admin.ModelAdmin):
    list_display = ['status', 'open_date', 'taxpayer_type', 'currency', 'costing_method', 'opened_at']


@admin.register(TaxRate)
class TaxRateAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'rate', 'taxpayer_type', 'is_active', 'sort']
    list_filter = ['taxpayer_type', 'is_active']


@admin.register(OpeningInventoryItem)
class OpeningInventoryItemAdmin(admin.ModelAdmin):
    list_display = ['warehouse', 'product', 'sku', 'quantity', 'unit_cost']


@admin.register(OpeningReceivablePayable)
class OpeningReceivablePayableAdmin(admin.ModelAdmin):
    list_display = ['direction', 'partner', 'amount']
    list_select_related = ['partner']


@admin.register(OpeningFundItem)
class OpeningFundItemAdmin(admin.ModelAdmin):
    list_display = ['category', 'account_name', 'amount']
