from decimal import Decimal

from rest_framework import serializers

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


class WaterProductConfigSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True)
    water_type_display = serializers.CharField(source='get_water_type_display', read_only=True)

    class Meta:
        model = WaterProductConfig
        fields = [
            'id', 'product', 'product_name', 'water_type', 'water_type_display',
            'is_bucket_deposit', 'deposit_price', 'buy_count', 'give_buckets',
            'total_buckets', 'expire_days', 'delivery_fee', 'delivery_fee_once',
            'min_delivery_buckets', 'credit_amount', 'allow_pickup',
            'sort', 'status', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def validate(self, attrs):
        water_type = attrs.get(
            'water_type', getattr(self.instance, 'water_type', 0),
        )
        buy_count = attrs.get('buy_count', getattr(self.instance, 'buy_count', 0))
        give_buckets = attrs.get(
            'give_buckets', getattr(self.instance, 'give_buckets', 0),
        )
        attrs['total_buckets'] = buy_count + give_buckets
        if attrs.get('deposit_price', 0) is not None and attrs.get('deposit_price', 0) < 0:
            raise serializers.ValidationError({'deposit_price': '单桶押金不能为负'})
        if attrs.get('delivery_fee', 0) is not None and attrs.get('delivery_fee', 0) < 0:
            raise serializers.ValidationError({'delivery_fee': '配送费不能为负'})
        if attrs.get('credit_amount', 0) is not None and attrs.get('credit_amount', 0) < 0:
            raise serializers.ValidationError({'credit_amount': '信用额度不能为负'})
        return attrs


class TicketAccountSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    available_buckets = serializers.IntegerField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = TicketAccount
        fields = [
            'id', 'user', 'user_name', 'product', 'product_name', 'ticket_no',
            'total_buckets', 'used_buckets', 'remaining_buckets',
            'available_buckets', 'prepaid_delivery_buckets', 'prepaid_delivery_fee',
            'valid_start', 'valid_end', 'is_new_customer', 'deposit_paid',
            'deposit_amount', 'status', 'status_display', 'original_order_id',
            'water_ticket_amount', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'total_buckets', 'used_buckets', 'remaining_buckets',
            'created_at', 'updated_at',
        ]


class TicketLogSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = TicketLog
        fields = [
            'id', 'user', 'user_name', 'account', 'order_id', 'change_buckets',
            'before_buckets', 'after_buckets', 'type', 'type_display', 'remark',
            'source_type', 'source_id', 'created_at',
        ]
        read_only_fields = fields


class BucketDepositSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = BucketDeposit
        fields = [
            'id', 'user', 'user_name', 'order_id', 'deposit_count',
            'deposit_amount', 'paid_amount', 'status', 'status_display',
            'pay_order_id', 'pay_order_id_text', 'pay_type', 'paid_time',
            'remark', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DepositLogSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = DepositLog
        fields = [
            'id', 'user', 'type', 'type_display', 'bucket_count', 'amount',
            'unit_price', 'order_sn', 'pay_type', 'status', 'before_count',
            'after_count', 'operator', 'remark', 'created_at',
        ]
        read_only_fields = fields


class BucketCreditSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    available = serializers.IntegerField(read_only=True)

    class Meta:
        model = BucketCredit
        fields = [
            'id', 'user', 'user_name', 'product', 'product_name',
            'credit_total', 'credit_used', 'available', 'updated_at',
        ]


class BucketDebtSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')

    class Meta:
        model = BucketDebt
        fields = [
            'id', 'user', 'user_name', 'order_id', 'delivery_man_id', 'store',
            'store_name', 'product', 'product_name', 'delivery_buckets',
            'deposit_count', 'debt_buckets', 'unit_price', 'debt_amount',
            'status', 'status_display', 'paid_time', 'remark',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['debt_buckets', 'debt_amount', 'created_at', 'updated_at']


class BucketBaselineSerializer(serializers.ModelSerializer):
    class Meta:
        model = BucketBaseline
        fields = '__all__'


class BucketLeaseCompanySerializer(serializers.ModelSerializer):
    bucket_count = serializers.SerializerMethodField()

    class Meta:
        model = BucketLeaseCompany
        fields = [
            'id', 'company_name', 'contact_name', 'phone', 'address',
            'total_leased', 'total_returned', 'current_holding',
            'bucket_count', 'status', 'created_at', 'updated_at',
        ]
        read_only_fields = ['total_leased', 'total_returned', 'current_holding', 'created_at', 'updated_at']

    def get_bucket_count(self, obj):
        return obj.buckets.count()


class BucketLeaseContractSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='lease_company.company_name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = BucketLeaseContract
        fields = [
            'id', 'contract_no', 'lease_company', 'company_name', 'factory_id',
            'bucket_count', 'unit_price_daily', 'start_date', 'expected_end_date',
            'actual_end_date', 'status', 'status_display', 'remark',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class BucketInstanceSerializer(serializers.ModelSerializer):
    state_display = serializers.CharField(source='get_current_state_display', read_only=True)
    holder_type_display = serializers.CharField(source='get_current_holder_type_display', read_only=True)
    lease_company_name = serializers.CharField(source='lease_company.company_name', read_only=True, default='')
    store_name = serializers.CharField(source='store.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    customer_name = serializers.CharField(source='customer.username', read_only=True, default='')

    class Meta:
        model = BucketInstance
        fields = [
            'id', 'bucket_no', 'bucket_code', 'spec', 'lease_company',
            'lease_company_name', 'lease_contract', 'lease_batch_no',
            'lease_unit_price', 'current_state', 'state_display',
            'current_holder_type', 'holder_type_display', 'current_holder_id',
            'product', 'product_name', 'factory_id', 'store', 'store_name',
            'customer', 'customer_name', 'lease_in_time', 'factory_stock_time',
            'depart_from_factory_time', 'arrive_store_time',
            'deliver_to_customer_time', 'return_to_store_time',
            'depart_to_factory_time', 'return_to_factory_time',
            'return_to_lease_time', 'cycle_count', 'current_cycle_start',
            'deposit_paid', 'deposit_order_id', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'current_state', 'current_holder_type', 'current_holder_id',
            'cycle_count', 'created_at', 'updated_at',
        ]


class BucketLifecycleLogSerializer(serializers.ModelSerializer):
    from_state_display = serializers.CharField(source='get_from_state_display', read_only=True, default='')
    to_state_display = serializers.CharField(source='get_to_state_display', read_only=True)
    operator_name = serializers.CharField(source='operator.username', read_only=True, default='')

    class Meta:
        model = BucketLifecycleLog
        fields = [
            'id', 'bucket', 'from_state', 'from_state_display', 'to_state',
            'to_state_display', 'event', 'operator_type', 'operator',
            'operator_name', 'store', 'vehicle_id', 'customer', 'remark',
            'occurred_at', 'created_at',
        ]
        read_only_fields = fields


class BucketLeaseBillingSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = BucketLeaseBilling
        fields = [
            'id', 'contract', 'period_start', 'period_end', 'leased_count',
            'billable_days', 'unit_price_daily', 'amount', 'status',
            'status_display', 'remark', 'created_at', 'updated_at',
        ]
        read_only_fields = ['amount', 'created_at', 'updated_at']


class TicketAdjustSerializer(serializers.Serializer):
    user = serializers.IntegerField(required=False)
    product = serializers.IntegerField(required=False, allow_null=True)
    change_buckets = serializers.IntegerField()
    remark = serializers.CharField(required=False, allow_blank=True, default='后台调整')
    source_id = serializers.IntegerField(required=False, allow_null=True)


class DepositPaySerializer(serializers.Serializer):
    user = serializers.IntegerField()
    count = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    order_id = serializers.IntegerField(required=False, default=0)
    pay_type = serializers.CharField(required=False, allow_blank=True, default='')
    pay_order_id_text = serializers.CharField(required=False, allow_blank=True, default='')
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class DebtPaySerializer(serializers.Serializer):
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class DepositRefundSerializer(serializers.Serializer):
    user = serializers.IntegerField()
    count = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    order_id = serializers.CharField(required=False, allow_blank=True, default='')
    remark = serializers.CharField(required=False, allow_blank=True, default='退桶退款')


class CreditGrantSerializer(serializers.Serializer):
    user = serializers.IntegerField()
    product = serializers.IntegerField(required=False, allow_null=True)
    count = serializers.IntegerField(min_value=1)


class CreditChangeSerializer(serializers.Serializer):
    count = serializers.IntegerField(min_value=1)


class EmptyBucketReturnSerializer(serializers.Serializer):
    bucket_nos = serializers.ListField(
        child=serializers.CharField(max_length=64), allow_empty=False,
    )
    customer = serializers.IntegerField(required=False, allow_null=True)
    store = serializers.IntegerField(required=False, allow_null=True)
    refund_deposit = serializers.BooleanField(required=False, default=True)
    unit_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, default=Decimal('30.00'),
    )
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class BillingStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[1, 2, 3])
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class BucketTransitionSerializer(serializers.Serializer):
    to_state = serializers.IntegerField()
    event = serializers.CharField()
    store = serializers.IntegerField(required=False, allow_null=True)
    customer = serializers.IntegerField(required=False, allow_null=True)
    vehicle_id = serializers.IntegerField(required=False, default=0)
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class BucketBatchRegisterSerializer(serializers.Serializer):
    company = serializers.IntegerField(required=False)
    count = serializers.IntegerField(min_value=1)
    contract = serializers.IntegerField(required=False, allow_null=True)
    prefix = serializers.CharField(required=False, default='BK')
    spec = serializers.CharField(required=False, default='17L')
    product = serializers.IntegerField(required=False, allow_null=True)
    factory_id = serializers.IntegerField(required=False, default=0)


class LeaseBillingSerializer(serializers.Serializer):
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    remark = serializers.CharField(required=False, allow_blank=True, default='')