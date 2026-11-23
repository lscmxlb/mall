from django.contrib import admin

from .models import (
    BrokerageDebt,
    BrokerageFrozen,
    BrokerageLog,
    BrokerageRule,
    GroupLeaderApply,
    LeaderApply,
    SalesmanAccount,
    SalesmanCustomer,
    SalesmanSetting,
    SpreadApply,
    SpreadRelation,
)


@admin.register(BrokerageRule)
class BrokerageRuleAdmin(admin.ModelAdmin):
    list_display = ('division_uid', 'target_type', 'target_id', 'base_product', 'brokerage_mode', 'brokerage_per_bucket', 'brokerage_percent', 'status')
    list_filter = ('target_type', 'brokerage_mode', 'status')
    search_fields = ('division_uid', 'remark')
    raw_id_fields = ('base_product',)


@admin.register(SpreadRelation)
class SpreadRelationAdmin(admin.ModelAdmin):
    list_display = ('user', 'spreader', 'source', 'bound_at')
    search_fields = ('user__username', 'spreader__username')
    raw_id_fields = ('user', 'spreader')


@admin.register(BrokerageLog)
class BrokerageLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'log_type', 'title', 'number', 'balance', 'pm', 'status', 'frozen_time', 'order_sn', 'created_at')
    list_filter = ('log_type', 'status', 'pm')
    search_fields = ('user__username', 'title', 'order_sn', 'source_type')
    raw_id_fields = ('user',)


@admin.register(BrokerageFrozen)
class BrokerageFrozenAdmin(admin.ModelAdmin):
    list_display = ('user', 'price', 'frozen_time', 'status', 'order_sn')
    list_filter = ('status',)
    raw_id_fields = ('user', 'log')


@admin.register(BrokerageDebt)
class BrokerageDebtAdmin(admin.ModelAdmin):
    list_display = ('user', 'order_sn', 'refund_ref', 'debt_amount', 'repaid_amount', 'status')
    list_filter = ('status',)
    raw_id_fields = ('user',)


@admin.register(SalesmanSetting)
class SalesmanSettingAdmin(admin.ModelAdmin):
    list_display = ('key', 'updated_at')
    search_fields = ('key',)


@admin.register(SalesmanCustomer)
class SalesmanCustomerAdmin(admin.ModelAdmin):
    list_display = ('salesman', 'customer_name', 'customer_phone', 'follow_status', 'bind_status', 'visit_count', 'updated_at')
    list_filter = ('follow_status', 'bind_status', 'is_history')
    search_fields = ('customer_name', 'customer_phone', 'salesman__username')
    raw_id_fields = ('salesman', 'customer')


@admin.register(SalesmanAccount)
class SalesmanAccountAdmin(admin.ModelAdmin):
    list_display = ('salesman', 'record_type', 'order_sn', 'customer_name', 'bucket_num', 'debt_bucket', 'promo_fee', 'created_at')
    list_filter = ('record_type',)
    search_fields = ('salesman__username', 'customer_name', 'order_sn')
    raw_id_fields = ('salesman', 'customer')


@admin.register(SpreadApply)
class SpreadApplyAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'real_name', 'phone', 'status', 'apply_leader', 'created_at')
    list_filter = ('status', 'apply_leader')
    search_fields = ('applicant__username', 'real_name', 'phone')
    raw_id_fields = ('applicant', 'leader_supervisor', 'audit_by')


@admin.register(LeaderApply)
class LeaderApplyAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'name', 'phone', 'area', 'status', 'source', 'created_at')
    list_filter = ('status', 'source')
    search_fields = ('applicant__username', 'name', 'phone')
    raw_id_fields = ('applicant', 'supervisor', 'spread_apply', 'audit_by', 'store')


@admin.register(GroupLeaderApply)
class GroupLeaderApplyAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'apply_type', 'store', 'status', 'created_at')
    list_filter = ('apply_type', 'status')
    raw_id_fields = ('applicant', 'store', 'audit_by')