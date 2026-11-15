from django.contrib import admin

from .models import (
    AccountingProfile,
    Allocation,
    Bank,
    BankAccount,
    BankStatement,
    BankStatementLine,
    Cash,
    CashBook,
    CashLine,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    Receivable,
    Tax,
    TaxCategory,
    TaxDeclaration,
    TaxDeclarationLine,
)


@admin.register(AccountingProfile)
class AccountingProfileAdmin(admin.ModelAdmin):
    list_display = ['status', 'open_date', 'taxpayer_type', 'currency', 'costing_method', 'opened_at']


@admin.register(TaxCategory)
class TaxCategoryAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'is_active']
    search_fields = ['code', 'name']


@admin.register(Tax)
class TaxAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'rate', 'taxpayer_type', 'tax_type', 'category', 'is_active', 'sort']
    list_filter = ['taxpayer_type', 'tax_type', 'is_active']
    list_select_related = ['category']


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
    list_display = [
        'doc_no', 'direction', 'partner', 'amount', 'method', 'bank_account',
        'doc_date', 'doc_status', 'posted',
    ]
    list_filter = ['direction', 'method', 'doc_status', 'posted']
    search_fields = ['doc_no', 'partner__name']
    list_select_related = ['partner', 'bank_account']


@admin.register(Allocation)
class AllocationAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'partner', 'doc_date', 'doc_status', 'posted']
    list_filter = ['doc_status', 'posted']
    search_fields = ['doc_no', 'partner__name']
    list_select_related = ['partner']


@admin.register(Bank)
class BankAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'is_active']
    search_fields = ['code', 'name']


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'bank', 'account_no', 'currency', 'gl_account', 'is_active']
    list_filter = ['is_active']
    list_select_related = ['bank', 'currency', 'gl_account']


class BankStatementLineInline(admin.TabularInline):
    model = BankStatementLine
    extra = 0


@admin.register(BankStatement)
class BankStatementAdmin(admin.ModelAdmin):
    list_display = ['statement_no', 'bank_account', 'statement_date', 'end_balance', 'status']
    list_filter = ['status', 'bank_account']
    search_fields = ['statement_no']
    list_select_related = ['bank_account']
    inlines = [BankStatementLineInline]


@admin.register(CashBook)
class CashBookAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'gl_account', 'currency', 'is_active']
    list_select_related = ['gl_account', 'currency']


class CashLineInline(admin.TabularInline):
    model = CashLine
    extra = 0


@admin.register(Cash)
class CashAdmin(admin.ModelAdmin):
    list_display = ['doc_no', 'doc_date', 'cash_book', 'doc_status', 'posted']
    list_filter = ['doc_status', 'posted']
    search_fields = ['doc_no']
    list_select_related = ['cash_book']
    inlines = [CashLineInline]


class TaxDeclarationLineInline(admin.TabularInline):
    model = TaxDeclarationLine
    extra = 0


@admin.register(TaxDeclaration)
class TaxDeclarationAdmin(admin.ModelAdmin):
    list_display = ['period', 'declaration_type', 'status', 'taxable_amount', 'tax_amount', 'filed_at']
    list_filter = ['declaration_type', 'status']
    list_select_related = ['period']
    inlines = [TaxDeclarationLineInline]
