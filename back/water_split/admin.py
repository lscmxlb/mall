from django.contrib import admin

from .models import (
    CompanyBalance,
    DepositCustody,
    FundPool,
    SplitAccount,
    SplitDailyReport,
    SplitOrder,
    SplitRecord,
    SplitRefundLog,
    SplitRule,
    SplitRuleItem,
    SplitSettleLog,
    YsepayBankImport,
    YsepayBankReconcileMark,
    YsepayBankStatement,
    YsepayDivLog,
    YsepayTrade,
)


class SplitRuleItemInline(admin.TabularInline):
    model = SplitRuleItem
    extra = 0


@admin.register(SplitAccount)
class SplitAccountAdmin(admin.ModelAdmin):
    list_display = ('account_name', 'account_type', 'ref_id', 'ysepay_merc_id', 'status')
    list_filter = ('account_type', 'status', 'ysepay_onboard_status')
    search_fields = ('account_name', 'phone', 'ysepay_merc_id')


@admin.register(FundPool)
class FundPoolAdmin(admin.ModelAdmin):
    list_display = ('pool_name', 'pool_code', 'pool_type', 'sort', 'status')
    list_filter = ('pool_type', 'status')


@admin.register(SplitRule)
class SplitRuleAdmin(admin.ModelAdmin):
    list_display = ('rule_name', 'product', 'region', 'status')
    list_filter = ('status', 'region')
    inlines = [SplitRuleItemInline]


@admin.register(SplitOrder)
class SplitOrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'legacy_order_id', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'region')
    search_fields = ('order__order_number',)


@admin.register(SplitRecord)
class SplitRecordAdmin(admin.ModelAdmin):
    list_display = ('split_order', 'account', 'fund_pool_code', 'gross_amount', 'net_amount', 'settle_status')
    list_filter = ('settle_status', 'fund_pool_code', 'is_custody')


@admin.register(DepositCustody)
class DepositCustodyAdmin(admin.ModelAdmin):
    list_display = ('id', 'account', 'user', 'deposit_count', 'deposit_amount', 'returned_amount', 'status')
    list_filter = ('status',)


@admin.register(SplitRefundLog)
class SplitRefundLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'split_order', 'refund_id', 'refund_price', 'cum_ratio', 'is_full')
    list_filter = ('is_full',)


@admin.register(SplitSettleLog)
class SplitSettleLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'account', 'net_amount', 'status', 'operator', 'created_at')
    list_filter = ('status',)


@admin.register(CompanyBalance)
class CompanyBalanceAdmin(admin.ModelAdmin):
    list_display = ('account', 'total_income', 'total_settled', 'total_fee', 'balance')


@admin.register(SplitDailyReport)
class SplitDailyReportAdmin(admin.ModelAdmin):
    list_display = ('report_date', 'region_key', 'status', 'order_count', 'split_amount')
    list_filter = ('status', 'region_key')


@admin.register(YsepayTrade)
class YsepayTradeAdmin(admin.ModelAdmin):
    list_display = ('out_order_id', 'order_id_text', 'amount', 'status', 'notify_time')
    list_filter = ('status', 'deliver_status')
    search_fields = ('out_order_id', 'order_id_text', 'trade_sn')


@admin.register(YsepayDivLog)
class YsepayDivLogAdmin(admin.ModelAdmin):
    list_display = ('out_order_id', 'order_id_text', 'amount', 'div_total', 'status')
    list_filter = ('status',)
    search_fields = ('out_order_id', 'order_id_text')


@admin.register(YsepayBankImport)
class YsepayBankImportAdmin(admin.ModelAdmin):
    list_display = ('id', 'merc_id', 'period', 'row_total', 'income_amount', 'expense_amount', 'status')
    list_filter = ('status',)


@admin.register(YsepayBankStatement)
class YsepayBankStatementAdmin(admin.ModelAdmin):
    list_display = ('trade_date', 'merc_id', 'direction', 'amount', 'fee', 'net_amount', 'serial_no')
    list_filter = ('direction', 'merc_id')


@admin.register(YsepayBankReconcileMark)
class YsepayBankReconcileMarkAdmin(admin.ModelAdmin):
    list_display = ('merc_id', 'trade_date', 'status', 'remark')