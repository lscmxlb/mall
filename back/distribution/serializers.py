from django.contrib.auth import get_user_model
from rest_framework import serializers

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
    Withdrawal,
)

User = get_user_model()


class BrokerageRuleSerializer(serializers.ModelSerializer):
    product_title = serializers.CharField(source='base_product.title', read_only=True)

    class Meta:
        model = BrokerageRule
        fields = (
            'id', 'division_uid', 'target_type', 'target_id', 'base_product',
            'product_title', 'brokerage_mode', 'brokerage_per_bucket',
            'brokerage_new', 'brokerage_repeat', 'brokerage_percent', 'status',
            'remark', 'created_at', 'updated_at',
        )
        read_only_fields = ('created_at', 'updated_at')


class SpreadRelationSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    spreader_username = serializers.CharField(source='spreader.username', read_only=True)

    class Meta:
        model = SpreadRelation
        fields = ('id', 'user', 'username', 'spreader', 'spreader_username', 'source', 'bound_at')
        read_only_fields = fields


class SpreadBindSerializer(serializers.Serializer):
    spreader = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    source = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')


class BrokerageLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = BrokerageLog
        fields = (
            'id', 'user', 'username', 'link_id', 'log_type', 'title', 'number',
            'balance', 'pm', 'mark', 'status', 'take', 'frozen_time',
            'source_type', 'source_id', 'order_sn', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class BrokerageFrozenSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = BrokerageFrozen
        fields = ('id', 'user', 'username', 'log', 'price', 'frozen_time', 'status', 'order_sn', 'created_at')
        read_only_fields = fields


class BrokerageDebtSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = BrokerageDebt
        fields = (
            'id', 'user', 'username', 'order_sn', 'refund_ref', 'debt_amount',
            'repaid_amount', 'status', 'remark', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class BrokerageSummarySerializer(serializers.Serializer):
    available = serializers.DecimalField(max_digits=12, decimal_places=2)
    frozen = serializers.DecimalField(max_digits=12, decimal_places=2)
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    debt = serializers.DecimalField(max_digits=12, decimal_places=2)


class SalesmanSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesmanSetting
        fields = ('id', 'key', 'value', 'created_at', 'updated_at')
        read_only_fields = ('created_at', 'updated_at')


class SalesmanCustomerSerializer(serializers.ModelSerializer):
    salesman_username = serializers.CharField(source='salesman.username', read_only=True)
    customer_username = serializers.CharField(source='customer.username', read_only=True)

    class Meta:
        model = SalesmanCustomer
        fields = (
            'id', 'salesman', 'salesman_username', 'customer', 'customer_username',
            'customer_name', 'customer_phone', 'follow_status', 'bind_status',
            'is_history', 'first_visit_time', 'last_visit_time', 'last_revisit_time',
            'next_revisit_time', 'visit_count', 'revisit_count', 'created_at', 'updated_at',
        )
        read_only_fields = (
            'first_visit_time', 'last_visit_time', 'last_revisit_time',
            'visit_count', 'revisit_count', 'created_at', 'updated_at',
        )


class SalesmanCustomerCreateSerializer(serializers.ModelSerializer):
    salesman = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)

    class Meta:
        model = SalesmanCustomer
        fields = (
            'id', 'salesman', 'customer', 'customer_name', 'customer_phone', 'follow_status',
            'bind_status', 'is_history', 'next_revisit_time',
        )
        read_only_fields = ('id',)
        validators = []


class SalesmanVisitSerializer(serializers.Serializer):
    follow_status = serializers.IntegerField(min_value=0, max_value=4, required=False)
    bind_status = serializers.IntegerField(min_value=0, max_value=3, required=False)
    next_revisit_time = serializers.DateField(required=False)
    visited_at = serializers.DateTimeField(required=False)


class SalesmanAccountSerializer(serializers.ModelSerializer):
    salesman_username = serializers.CharField(source='salesman.username', read_only=True)
    customer_username = serializers.CharField(source='customer.username', read_only=True)

    class Meta:
        model = SalesmanAccount
        fields = (
            'id', 'record_type', 'salesman', 'salesman_username', 'division_uid',
            'source_type', 'source_id', 'order_sn', 'refund_ref', 'customer',
            'customer_username', 'customer_name', 'bucket_num', 'debt_bucket',
            'promo_fee', 'is_manual', 'remark', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class SalesmanGiftSerializer(serializers.Serializer):
    salesman = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    order_sn = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    order_id = serializers.IntegerField(min_value=1)
    customer = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    customer_name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    bucket_num = serializers.IntegerField(min_value=1)
    debt_bucket = serializers.IntegerField(required=False, allow_null=True)
    promo_fee = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    division_uid = serializers.IntegerField(min_value=0, required=False, default=0)
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class SalesmanRecoverySerializer(serializers.Serializer):
    salesman = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    refund_ref = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    refund_id = serializers.IntegerField(min_value=1)
    order_sn = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    customer = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    customer_name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    debt_bucket = serializers.IntegerField(min_value=1)
    promo_fee = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    division_uid = serializers.IntegerField(min_value=0, required=False, default=0)
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class SpreadApplySerializer(serializers.ModelSerializer):
    applicant_username = serializers.CharField(source='applicant.username', read_only=True)
    audit_username = serializers.CharField(source='audit_by.username', read_only=True)

    class Meta:
        model = SpreadApply
        fields = (
            'id', 'applicant', 'applicant_username', 'nickname', 'real_name', 'phone',
            'content', 'status', 'refusal_reason', 'apply_leader', 'leader_supervisor',
            'leader_area', 'audit_by', 'audit_username', 'audit_time', 'created_at', 'updated_at',
        )
        read_only_fields = (
            'applicant', 'status', 'refusal_reason', 'audit_by', 'audit_time',
            'created_at', 'updated_at',
        )


class SpreadApplyCreateSerializer(serializers.Serializer):
    nickname = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    real_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')
    content = serializers.CharField(max_length=1000, required=False, allow_blank=True, default='')
    apply_leader = serializers.BooleanField(required=False, default=False)
    leader_supervisor = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    leader_area = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')


class LeaderApplySerializer(serializers.ModelSerializer):
    applicant_username = serializers.CharField(source='applicant.username', read_only=True)
    supervisor_username = serializers.CharField(source='supervisor.username', read_only=True)
    audit_username = serializers.CharField(source='audit_by.username', read_only=True)

    class Meta:
        model = LeaderApply
        fields = (
            'id', 'applicant', 'applicant_username', 'name', 'phone', 'area', 'remark',
            'supervisor', 'supervisor_username', 'status', 'source', 'spread_apply',
            'audit_by', 'audit_username', 'audit_remark', 'audit_time', 'store',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'applicant', 'status', 'source', 'spread_apply', 'audit_by',
            'audit_remark', 'audit_time', 'store', 'created_at', 'updated_at',
        )


class LeaderApplyCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    area = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    supervisor = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)


class GroupLeaderApplySerializer(serializers.ModelSerializer):
    applicant_username = serializers.CharField(source='applicant.username', read_only=True)
    audit_username = serializers.CharField(source='audit_by.username', read_only=True)

    class Meta:
        model = GroupLeaderApply
        fields = (
            'id', 'apply_type', 'applicant', 'applicant_username', 'store', 'payload',
            'status', 'audit_by', 'audit_username', 'audit_remark', 'audit_time',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'applicant', 'status', 'audit_by', 'audit_remark', 'audit_time',
            'created_at', 'updated_at',
        )


class GroupLeaderApplyCreateSerializer(serializers.Serializer):
    apply_type = serializers.ChoiceField(choices=[1, 2], default=1)
    store = serializers.PrimaryKeyRelatedField(
        queryset=GroupLeaderApply._meta.get_field('store').related_model.objects.all(),
        required=False, allow_null=True,
    )
    payload = serializers.JSONField(required=False)


class AuditSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    remark = serializers.CharField(max_length=1000, required=False, allow_blank=True, default='')
    store = serializers.PrimaryKeyRelatedField(
        queryset=GroupLeaderApply._meta.get_field('store').related_model.objects.all(),
        required=False, allow_null=True,
    )

class WithdrawalSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    audit_by_name = serializers.CharField(source='audit_by.username', read_only=True, default='')

    class Meta:
        model = Withdrawal
        fields = (
            'id', 'user', 'username', 'amount', 'fee', 'net_amount', 'method',
            'method_display', 'real_name', 'bank_name', 'bank_account',
            'alipay_account', 'status', 'status_display', 'remark', 'audit_remark',
            'audit_by', 'audit_by_name', 'audit_at', 'created_at', 'updated_at',
        )
        read_only_fields = (
            'fee', 'net_amount', 'status', 'audit_remark', 'audit_by',
            'audit_at', 'created_at', 'updated_at',
        )


class WithdrawalApplySerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    method = serializers.ChoiceField(choices=Withdrawal.METHOD_CHOICES, default='bank')
    real_name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    bank_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    bank_account = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    alipay_account = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class WithdrawalAuditSerializer(serializers.Serializer):
    approved = serializers.BooleanField()
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class TeamPerformanceMemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    username = serializers.CharField()
    name = serializers.CharField()
    level = serializers.IntegerField()
    commission_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    commission_month = serializers.DecimalField(max_digits=12, decimal_places=2)
    has_order = serializers.BooleanField()


class TeamPerformanceSerializer(serializers.Serializer):
    direct_count = serializers.IntegerField()
    team_count = serializers.IntegerField()
    commission_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    commission_month = serializers.DecimalField(max_digits=12, decimal_places=2)
    order_member_count = serializers.IntegerField()
    members = TeamPerformanceMemberSerializer(many=True)
