from django.contrib import admin

from .models import (
    InvoiceBatch,
    InvoiceBatchLine,
    MatchInv,
    MatchPO,
    RfQ,
    RfQInvite,
    RfQLine,
    RfQResponse,
    RfQResponseLine,
    Requisition,
    RequisitionLine,
)


class RequisitionLineInline(admin.TabularInline):
    model = RequisitionLine
    extra = 0


@admin.register(Requisition)
class RequisitionAdmin(admin.ModelAdmin):
    list_display = ('code', 'requester', 'department', 'status', 'required_date', 'created_at')
    list_filter = ('status',)
    search_fields = ('code', 'note')
    inlines = [RequisitionLineInline]


class RfQLineInline(admin.TabularInline):
    model = RfQLine
    extra = 0


class RfQInviteInline(admin.TabularInline):
    model = RfQInvite
    extra = 0


@admin.register(RfQ)
class RfQAdmin(admin.ModelAdmin):
    list_display = ('code', 'requisition', 'status', 'due_date', 'awarded_response', 'created_at')
    list_filter = ('status',)
    search_fields = ('code', 'note')
    inlines = [RfQLineInline, RfQInviteInline]


class RfQResponseLineInline(admin.TabularInline):
    model = RfQResponseLine
    extra = 0


@admin.register(RfQResponse)
class RfQResponseAdmin(admin.ModelAdmin):
    list_display = ('rfq', 'partner', 'status', 'total_amount', 'submitted_at')
    list_filter = ('status',)
    inlines = [RfQResponseLineInline]


class InvoiceBatchLineInline(admin.TabularInline):
    model = InvoiceBatchLine
    extra = 0


@admin.register(MatchPO)
class MatchPOAdmin(admin.ModelAdmin):
    list_display = ('invoice_line', 'purchase_order_item', 'status', 'quantity_diff', 'price_diff_amount')
    list_filter = ('status',)


@admin.register(MatchInv)
class MatchInvAdmin(admin.ModelAdmin):
    list_display = ('invoice_line', 'inout_line', 'status', 'quantity_diff', 'amount_diff')
    list_filter = ('status',)


@admin.register(InvoiceBatch)
class InvoiceBatchAdmin(admin.ModelAdmin):
    list_display = ('doc_no', 'partner', 'doc_date', 'total_amount', 'doc_status')
    list_filter = ('doc_status',)
    search_fields = ('doc_no',)
    inlines = [InvoiceBatchLineInline]
