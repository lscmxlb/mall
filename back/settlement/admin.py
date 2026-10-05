from django.contrib import admin

from .models import CommissionRule, Settlement, SettlementEntry


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'rate', 'is_active', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['name', 'category__name']
    raw_id_fields = ['category']


class SettlementEntryInline(admin.TabularInline):
    model = SettlementEntry
    extra = 0
    fields = ['order_number', 'type', 'amount', 'commission', 'rate_snapshot', 'description', 'created_at']
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = ['number', 'merchant', 'period_start', 'period_end', 'total_sales',
                    'platform_commission', 'refund_amount', 'settlement_amount', 'status', 'created_at']
    list_filter = ['status']
    search_fields = ['number', 'merchant__name']
    raw_id_fields = ['merchant', 'created_by']
    date_hierarchy = 'created_at'
    inlines = [SettlementEntryInline]


@admin.register(SettlementEntry)
class SettlementEntryAdmin(admin.ModelAdmin):
    list_display = ['order_number', 'merchant', 'type', 'amount', 'commission', 'rate_snapshot',
                    'settlement', 'created_at']
    list_filter = ['type']
    search_fields = ['order_number', 'merchant__name']
    raw_id_fields = ['merchant', 'order', 'settlement']
    date_hierarchy = 'created_at'
