from django.contrib import admin

from .models import (
    Campaign,
    Channel,
    CommissionLine,
    CommissionRule,
    CommissionRun,
    PosOrder,
    PosOrderLine,
    PosPayment,
    PosShift,
    PosTerminal,
    Quotation,
    QuotationLine,
    SalesOrder,
    SalesOrderItem,
    SalesOrderLog,
    Subscription,
    SubscriptionBilling,
    SubscriptionType,
)


class QuotationLineInline(admin.TabularInline):
    model = QuotationLine
    extra = 0


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ('code', 'partner', 'doc_date', 'status', 'total_amount', 'created_at')
    list_filter = ('status',)
    search_fields = ('code', 'partner__name', 'note')
    inlines = [QuotationLineInline]


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 0


class SalesOrderLogInline(admin.TabularInline):
    model = SalesOrderLog
    extra = 0
    readonly_fields = ('user', 'action', 'description', 'created_at')


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'partner', 'status', 'source_type', 'total_amount', 'order_date', 'created_at',
    )
    list_filter = ('status', 'source_type')
    search_fields = ('code', 'partner__name', 'note')
    inlines = [SalesOrderItemInline, SalesOrderLogInline]


@admin.register(PosTerminal)
class PosTerminalAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'warehouse', 'price_list', 'customer', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name', 'note')


@admin.register(PosShift)
class PosShiftAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'terminal', 'status', 'opened_by', 'opened_at', 'opening_cash',
        'expected_cash', 'counted_cash', 'cash_difference',
    )
    list_filter = ('status', 'terminal')
    search_fields = ('code', 'terminal__name', 'note')


class PosOrderLineInline(admin.TabularInline):
    model = PosOrderLine
    extra = 0


class PosPaymentInline(admin.TabularInline):
    model = PosPayment
    extra = 0


@admin.register(PosOrder)
class PosOrderAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'terminal', 'shift', 'customer', 'status', 'total_amount',
        'paid_amount', 'change_amount', 'doc_date', 'created_at',
    )
    list_filter = ('status', 'terminal')
    search_fields = ('code', 'customer__name', 'note')
    inlines = [PosOrderLineInline, PosPaymentInline]


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'salesperson', 'category', 'basis', 'rate', 'priority',
        'effective_from', 'effective_to', 'is_active',
    )
    list_filter = ('basis', 'is_active')
    search_fields = ('name', 'salesperson__username', 'category__name', 'note')


class CommissionLineInline(admin.TabularInline):
    model = CommissionLine
    extra = 0
    readonly_fields = (
        'source_key', 'invoice', 'invoice_line', 'payment_allocation', 'category',
        'rule', 'base_amount', 'rate', 'amount',
    )


@admin.register(CommissionRun)
class CommissionRunAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'salesperson', 'basis', 'period_start', 'period_end', 'status',
        'total_base', 'total_amount', 'line_count', 'payable', 'created_at',
    )
    list_filter = ('status', 'basis')
    search_fields = ('code', 'salesperson__username', 'note')
    inlines = [CommissionLineInline]


@admin.register(SubscriptionType)
class SubscriptionTypeAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'product', 'period_unit', 'period_count', 'price', 'tax_rate',
        'auto_renew', 'is_active',
    )
    list_filter = ('period_unit', 'auto_renew', 'is_active')
    search_fields = ('name', 'product__title', 'note')


class SubscriptionBillingInline(admin.TabularInline):
    model = SubscriptionBilling
    extra = 0
    readonly_fields = (
        'seq', 'period_start', 'period_end', 'due_date', 'amount', 'tax_amount',
        'total_amount', 'status', 'invoice', 'invoiced_at',
    )


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'partner', 'subscription_type', 'status', 'start_date',
        'next_billing_date', 'end_date', 'quantity', 'price', 'auto_renew',
    )
    list_filter = ('status', 'auto_renew', 'subscription_type')
    search_fields = ('code', 'partner__name', 'note')
    inlines = [SubscriptionBillingInline]


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'channel_type', 'is_active', 'created_at')
    list_filter = ('channel_type', 'is_active')
    search_fields = ('code', 'name', 'note')


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'name', 'channel', 'status', 'start_date', 'end_date',
        'budget', 'actual_cost', 'created_at',
    )
    list_filter = ('status', 'channel')
    search_fields = ('code', 'name', 'description', 'note')
