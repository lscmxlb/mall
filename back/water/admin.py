from django.contrib import admin

from .models import (
    BucketBaseline,
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseCompany,
    BucketLeaseContract,
    BucketLifecycleLog,
    DepositLog,
    TicketAccount,
    TicketLog,
    WaterProductConfig,
)


@admin.register(WaterProductConfig)
class WaterProductConfigAdmin(admin.ModelAdmin):
    list_display = ('product', 'buy_count', 'give_buckets', 'total_buckets', 'expire_days', 'status')
    list_filter = ('status',)
    search_fields = ('product__title',)


@admin.register(TicketAccount)
class TicketAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'ticket_no', 'total_buckets', 'used_buckets', 'remaining_buckets', 'status')
    list_filter = ('status', 'product')
    search_fields = ('user__username', 'ticket_no')
    raw_id_fields = ('user', 'product')


@admin.register(TicketLog)
class TicketLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'account', 'type', 'change_buckets', 'before_buckets', 'after_buckets', 'created_at')
    list_filter = ('type',)
    search_fields = ('user__username', 'remark')
    raw_id_fields = ('user', 'account')


@admin.register(BucketDeposit)
class BucketDepositAdmin(admin.ModelAdmin):
    list_display = ('user', 'deposit_count', 'paid_amount', 'status', 'pay_type', 'paid_time')
    list_filter = ('status', 'pay_type')
    search_fields = ('user__username', 'pay_order_id_text')
    raw_id_fields = ('user',)


@admin.register(DepositLog)
class DepositLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'bucket_count', 'amount', 'status', 'created_at')
    list_filter = ('type', 'status')
    raw_id_fields = ('user',)


@admin.register(BucketCredit)
class BucketCreditAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'credit_total', 'credit_used')
    search_fields = ('user__username',)
    raw_id_fields = ('user', 'product')


@admin.register(BucketDebt)
class BucketDebtAdmin(admin.ModelAdmin):
    list_display = ('user', 'order_id', 'debt_buckets', 'debt_amount', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('user__username',)
    raw_id_fields = ('user', 'store', 'product')


@admin.register(BucketBaseline)
class BucketBaselineAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'total_buckets', 'used_buckets', 'remaining_buckets', 'baseline_time')
    raw_id_fields = ('user', 'product', 'ticket_account')


@admin.register(BucketLeaseCompany)
class BucketLeaseCompanyAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'contact_name', 'phone', 'total_leased', 'current_holding', 'status')
    list_filter = ('status',)
    search_fields = ('company_name', 'phone')


@admin.register(BucketLeaseContract)
class BucketLeaseContractAdmin(admin.ModelAdmin):
    list_display = ('contract_no', 'lease_company', 'bucket_count', 'unit_price_daily', 'start_date', 'status')
    list_filter = ('status', 'lease_company')
    search_fields = ('contract_no',)


@admin.register(BucketInstance)
class BucketInstanceAdmin(admin.ModelAdmin):
    list_display = ('bucket_no', 'spec', 'current_state', 'lease_company', 'store', 'customer', 'cycle_count')
    list_filter = ('current_state', 'current_holder_type', 'lease_company')
    search_fields = ('bucket_no', 'bucket_code')
    raw_id_fields = ('lease_company', 'lease_contract', 'product', 'store', 'customer')


@admin.register(BucketLifecycleLog)
class BucketLifecycleLogAdmin(admin.ModelAdmin):
    list_display = ('bucket', 'from_state', 'to_state', 'event', 'operator_type', 'occurred_at')
    list_filter = ('to_state', 'operator_type')
    search_fields = ('bucket__bucket_no', 'event')
    raw_id_fields = ('bucket', 'operator', 'store', 'customer')


@admin.register(BucketLeaseBilling)
class BucketLeaseBillingAdmin(admin.ModelAdmin):
    list_display = ('contract', 'period_start', 'period_end', 'leased_count', 'amount', 'status')
    list_filter = ('status',)
    raw_id_fields = ('contract',)