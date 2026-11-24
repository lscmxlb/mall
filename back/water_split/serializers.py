from rest_framework import serializers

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


class SplitAccountSerializer(serializers.ModelSerializer):
    account_type_display = serializers.CharField(source='get_account_type_display', read_only=True)

    class Meta:
        model = SplitAccount
        fields = [
            'id', 'account_type', 'account_type_display', 'ref_id', 'account_name',
            'contact_name', 'phone', 'bank_name', 'bank_account', 'withdraw_fee_rate',
            'status', 'ysepay_onboard_status', 'ysepay_remote_status',
            'ysepay_third_flow_id', 'ysepay_sys_flow_id', 'ysepay_cust_id',
            'ysepay_sign_id', 'ysepay_auth_id', 'ysepay_merc_id', 'ysepay_last_error',
            'ysepay_onboard_time', 'ysepay_sign_time', 'onboard_profile',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class FundPoolSerializer(serializers.ModelSerializer):
    pool_type_display = serializers.CharField(source='get_pool_type_display', read_only=True)

    class Meta:
        model = FundPool
        fields = ['id', 'pool_name', 'pool_code', 'pool_type', 'pool_type_display', 'sort', 'status', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']


class SplitRuleItemSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.account_name', read_only=True)

    class Meta:
        model = SplitRuleItem
        fields = [
            'id', 'rule', 'account', 'account_name', 'fund_pool_code', 'amount_mode',
            'amount_value', 'withdraw_fee_rate', 'is_custody', 'is_subsidy', 'sort',
            'created_at',
        ]
        read_only_fields = ['created_at']


class SplitRuleSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    region_name = serializers.CharField(source='region.name', read_only=True, default='')
    items = SplitRuleItemSerializer(many=True, read_only=True)

    class Meta:
        model = SplitRule
        fields = [
            'id', 'rule_name', 'product', 'product_name', 'region', 'region_name',
            'status', 'remark', 'items', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class SplitRecordSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.account_name', read_only=True)
    settle_status_display = serializers.CharField(source='get_settle_status_display', read_only=True)

    class Meta:
        model = SplitRecord
        fields = [
            'id', 'split_order', 'account', 'account_name', 'account_type',
            'fund_pool_code', 'gross_amount', 'fee_rate', 'fee_amount', 'net_amount',
            'is_custody', 'is_subsidy', 'brokerage_linked', 'settle_status',
            'settle_status_display', 'settle_time', 'remark', 'created_at',
        ]
        read_only_fields = [
            'account_type', 'fee_rate', 'fee_amount', 'net_amount', 'brokerage_linked',
            'settle_status', 'settle_time', 'created_at',
        ]


class SplitOrderSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    records = SplitRecordSerializer(many=True, read_only=True)
    order_sn = serializers.CharField(source='order.order_number', read_only=True, default='')
    region_name = serializers.CharField(source='region.name', read_only=True, default='')

    class Meta:
        model = SplitOrder
        fields = [
            'id', 'order', 'order_sn', 'legacy_order_id', 'region', 'region_name',
            'region_key', 'rule', 'total_amount', 'pool_amounts', 'split_detail',
            'status', 'status_display', 'settle_time', 'records', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'pool_amounts', 'split_detail', 'status', 'settle_time', 'records',
            'created_at', 'updated_at',
        ]


class DepositCustodySerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.account_name', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = DepositCustody
        fields = [
            'id', 'account', 'account_name', 'user', 'user_name', 'order',
            'legacy_order_id', 'deposit_count', 'deposit_amount', 'rent_amount',
            'rent_fee', 'returned_amount', 'status', 'status_display',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['returned_amount', 'status', 'created_at', 'updated_at']


class SplitRefundLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SplitRefundLog
        fields = [
            'id', 'split_order', 'order', 'legacy_order_id', 'refund_id',
            'refund_price', 'order_pay_price', 'ratio_delta', 'cum_ratio',
            'clawed_detail', 'is_full', 'created_at',
        ]
        read_only_fields = fields


class SplitSettleLogSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.account_name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = SplitSettleLog
        fields = [
            'id', 'account', 'account_name', 'record_ids', 'gross_amount',
            'fee_amount', 'net_amount', 'bank_name', 'bank_account', 'bank_serial',
            'status', 'status_display', 'operator', 'remark', 'created_at', 'confirm_time',
        ]
        read_only_fields = [
            'record_ids', 'gross_amount', 'fee_amount', 'net_amount', 'created_at', 'confirm_time',
        ]


class CompanyBalanceSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.account_name', read_only=True)

    class Meta:
        model = CompanyBalance
        fields = [
            'id', 'account', 'account_name', 'total_income', 'total_settled',
            'total_fee', 'total_subsidy', 'balance', 'updated_at',
        ]
        read_only_fields = fields


class SplitDailyReportSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    region_name = serializers.CharField(source='region.name', read_only=True, default='')

    class Meta:
        model = SplitDailyReport
        fields = [
            'id', 'report_date', 'region', 'region_name', 'region_key', 'status',
            'status_display', 'order_count', 'split_amount', 'refund_count',
            'refund_amount', 'ysepay_diff_count', 'ysepay_diff_amount',
            'ysepay_pending_count', 'deposit_in', 'deposit_out', 'payload',
            'created_at', 'updated_at',
        ]
        read_only_fields = fields


class YsepayTradeSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = YsepayTrade
        fields = [
            'id', 'order', 'order_id_text', 'out_order_id', 'shop_date',
            'payee_merc_id', 'appid', 'openid', 'attach', 'msg_code', 'amount',
            'trade_sn', 'channel_recv_sn', 'channel_send_sn', 'refund_order_id',
            'refund_amount', 'status', 'status_display', 'notify_time',
            'deliver_status', 'deliver_time', 'deliver_fail_msg', 'confirm_time',
            'confirm_source', 'wx_ship_status', 'wx_ship_time', 'wx_ship_fail_msg',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class YsepayDivLogSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = YsepayDivLog
        fields = [
            'id', 'order', 'order_id_text', 'out_order_id', 'shop_date',
            'payee_merc_id', 'amount', 'is_divistion', 'division_mode', 'div_list',
            'div_total', 'status', 'status_display', 'sub_code', 'sub_msg',
            'skip_reason', 'req_id', 'notify_raw', 'notify_time', 'retry_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'div_total', 'div_list', 'status', 'sub_code', 'sub_msg', 'skip_reason',
            'req_id', 'notify_raw', 'notify_time', 'retry_count', 'created_at', 'updated_at',
        ]


class YsepayBankImportSerializer(serializers.ModelSerializer):
    class Meta:
        model = YsepayBankImport
        fields = [
            'id', 'merc_id', 'account_name', 'period', 'source_type', 'file_name',
            'file_path', 'file_ext', 'row_total', 'income_count', 'income_amount',
            'fee_amount', 'expense_count', 'expense_amount', 'status', 'remark',
            'admin_id', 'created_at', 'updated_at',
        ]
        read_only_fields = fields


class YsepayBankStatementSerializer(serializers.ModelSerializer):
    class Meta:
        model = YsepayBankStatement
        fields = [
            'id', 'import_batch', 'merc_id', 'trade_date', 'direction', 'amount',
            'fee', 'net_amount', 'balance', 'counterparty', 'summary', 'serial_no',
            'raw_json', 'created_at',
        ]
        read_only_fields = fields


class YsepayBankReconcileMarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = YsepayBankReconcileMark
        fields = ['id', 'merc_id', 'trade_date', 'status', 'remark', 'admin_id', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']


class SplitOrderCreateSerializer(serializers.Serializer):
    order = serializers.IntegerField(required=False, allow_null=True)
    legacy_order_id = serializers.IntegerField(required=False, default=0, min_value=0)
    total_amount = serializers.DecimalField(max_digits=10, decimal_places=2, default=0)
    pool_amounts = serializers.JSONField(required=False, default=dict)
    rule = serializers.IntegerField(required=False, allow_null=True)
    region = serializers.IntegerField(required=False, allow_null=True)
    order_sn = serializers.CharField(required=False, allow_blank=True, default='')
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class SplitSettleSerializer(serializers.Serializer):
    operator = serializers.CharField(required=False, allow_blank=True, default='system')
    bank_serial = serializers.CharField(required=False, allow_blank=True, default='')


class SplitRefundSerializer(serializers.Serializer):
    refund_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    refund_id = serializers.IntegerField(required=False, default=0, min_value=0)
    order_pay_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)


class DepositCustodyCreateSerializer(serializers.Serializer):
    account = serializers.IntegerField()
    user = serializers.IntegerField()
    order = serializers.IntegerField(required=False, allow_null=True)
    legacy_order_id = serializers.IntegerField(required=False, default=0, min_value=0)
    deposit_count = serializers.IntegerField(required=False, default=0, min_value=0)
    deposit_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    rent_amount = serializers.DecimalField(max_digits=10, decimal_places=4, required=False, default=0)
    rent_fee = serializers.DecimalField(max_digits=10, decimal_places=4, required=False, default=0)


class DepositCustodyRefundSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)


class YsepayTradeRegisterSerializer(serializers.Serializer):
    out_order_id = serializers.CharField(max_length=32)
    order = serializers.IntegerField(required=False, allow_null=True)
    order_id_text = serializers.CharField(required=False, allow_blank=True, default='')
    amount = serializers.IntegerField(min_value=0)
    payee_merc_id = serializers.CharField(required=False, allow_blank=True, default='')
    appid = serializers.CharField(required=False, allow_blank=True, default='')
    openid = serializers.CharField(required=False, allow_blank=True, default='')
    attach = serializers.CharField(required=False, allow_blank=True, default='')
    msg_code = serializers.CharField(required=False, allow_blank=True, default='')
    shop_date = serializers.CharField(required=False, allow_blank=True, default='')


class YsepayTradePaidSerializer(serializers.Serializer):
    trade_sn = serializers.CharField(required=False, allow_blank=True, default='')
    channel_recv_sn = serializers.CharField(required=False, allow_blank=True, default='')
    notify_time = serializers.IntegerField(required=False, default=0, min_value=0)


class YsepayDeliverSerializer(serializers.Serializer):
    fail_msg = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    delivered_at = serializers.IntegerField(required=False, allow_null=True)


class YsepayConfirmSerializer(serializers.Serializer):
    source = serializers.IntegerField(required=False, default=1, min_value=1, max_value=2)
    confirmed_at = serializers.IntegerField(required=False, allow_null=True)


class DivRegisterSerializer(serializers.Serializer):
    split_order = serializers.IntegerField()
    out_order_id = serializers.CharField(max_length=32)
    payee_merc_id = serializers.CharField(required=False, allow_blank=True, default='')
    shop_date = serializers.CharField(required=False, allow_blank=True, default='')


class DivResultSerializer(serializers.Serializer):
    status = serializers.IntegerField()
    sub_code = serializers.CharField(required=False, allow_blank=True, default='')
    sub_msg = serializers.CharField(required=False, allow_blank=True, default='')
    notify_raw = serializers.JSONField(required=False)
    notify_time = serializers.IntegerField(required=False, default=0, min_value=0)


class BankImportSerializer(serializers.Serializer):
    merc_id = serializers.CharField(max_length=32)
    account_name = serializers.CharField(required=False, allow_blank=True, default='')
    period = serializers.CharField(required=False, allow_blank=True, default='')
    file_name = serializers.CharField(required=False, allow_blank=True, default='')
    rows = serializers.ListField(child=serializers.DictField(), required=False)
    admin_id = serializers.IntegerField(required=False, default=0, min_value=0)


class DailyReportGenerateSerializer(serializers.Serializer):
    day = serializers.DateField(required=False)
    region = serializers.IntegerField(required=False, allow_null=True)