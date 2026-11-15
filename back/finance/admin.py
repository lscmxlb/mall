from django.contrib import admin

from .models import (
    AccountingProfile,
    Allocation,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    Receivable,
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


@admin.register(Payable)
class PayableAdmin(admin.ModelAdmin):
    list_display = ['code', 'partner', 'purchase_order', 'amount', 'paid_amount', 'status', 'due_date']
    list_filter = ['status']
    search_fields = ['code', 'partner__name']
    list_select_related = ['partner', 'purchase_order']


@admin.register(Receivable)
class ReceivableAdmin(admin.ModelAdmin):
    list_display = ['code', 'partner', 'sales_invoice', 'amount', 'received_amount', 'status', 'due_date']
    list_filter = ['status']
    search_fields = ['code', 'partner__name']
    list_select_related = ['partner', 'sales_invoice']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'direction', 'partner', 'amount', 'method', 'doc_date', 'doc_status', 'posted']
    list_filter = ['direction', 'method', 'doc_status', 'posted']
    search_fields = ['doc_no', 'partner__name']
    list_select_related = ['partner']


@admin.register(Allocation)
class AllocationAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'partner', 'doc_date', 'doc_status', 'posted']
    list_filter = ['doc_status', 'posted']
    search_fields = ['doc_no', 'partner__name']
    list_select_related = ['partner']
