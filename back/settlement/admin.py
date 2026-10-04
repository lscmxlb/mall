from django.contrib import admin
from .models import CommissionRule, Settlement, Transaction


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'rate', 'min_amount', 'is_active', 'effective_from']
    list_filter = ['is_active', 'category']
    search_fields = ['name']


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = ['merchant', 'period_start', 'period_end', 'total_sales', 'platform_commission',
                    'settlement_amount', 'status', 'created_at']
    list_filter = ['status']
    search_fields = ['merchant__name']
    raw_id_fields = ['merchant', 'created_by']
    date_hierarchy = 'created_at'


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['merchant', 'type', 'amount', 'balance', 'order', 'created_at']
    list_filter = ['type']
    search_fields = ['merchant__name', 'description']
    raw_id_fields = ['merchant', 'order']
    date_hierarchy = 'created_at'
