"""M3-7 订阅序列化器。"""
from rest_framework import serializers

from .models import Subscription, SubscriptionBilling, SubscriptionType


class SubscriptionTypeSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    period_unit_display = serializers.CharField(
        source='get_period_unit_display', read_only=True,
    )

    class Meta:
        model = SubscriptionType
        fields = [
            'id', 'name', 'product', 'product_name', 'period_unit',
            'period_unit_display', 'period_count', 'price', 'tax_rate',
            'auto_renew', 'is_active', 'note', 'created_at', 'updated_at',
        ]


class SubscriptionTypeWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    product_id = serializers.IntegerField()
    period_unit = serializers.ChoiceField(
        choices=SubscriptionType.PeriodUnit.choices, required=False,
        default=SubscriptionType.PeriodUnit.MONTH,
    )
    period_count = serializers.IntegerField(required=False, min_value=1, default=1)
    price = serializers.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_rate = serializers.DecimalField(
        max_digits=6, decimal_places=4, required=False, default=0,
    )
    auto_renew = serializers.BooleanField(required=False, default=True)
    is_active = serializers.BooleanField(required=False, default=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class SubscriptionBillingSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    invoice_no = serializers.CharField(source='invoice.doc_no', read_only=True, default='')

    class Meta:
        model = SubscriptionBilling
        fields = [
            'id', 'subscription', 'seq', 'period_start', 'period_end', 'due_date',
            'amount', 'tax_amount', 'total_amount', 'status', 'status_display',
            'invoice', 'invoice_no', 'invoiced_at', 'created_at',
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    subscription_type_name = serializers.CharField(
        source='subscription_type.name', read_only=True, default='',
    )
    product = serializers.IntegerField(source='subscription_type.product_id', read_only=True)
    product_name = serializers.CharField(
        source='subscription_type.product.title', read_only=True, default='',
    )
    period_unit = serializers.CharField(
        source='subscription_type.period_unit', read_only=True,
    )
    period_count = serializers.IntegerField(
        source='subscription_type.period_count', read_only=True,
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')
    created_by_name = serializers.CharField(
        source='created_by.username', read_only=True, default='',
    )
    period_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    billings = SubscriptionBillingSerializer(many=True, read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id', 'code', 'partner', 'partner_name', 'subscription_type',
            'subscription_type_name', 'product', 'product_name', 'status',
            'status_display', 'start_date', 'next_billing_date', 'end_date',
            'quantity', 'price', 'period_amount', 'tax_rate', 'currency',
            'currency_code', 'auto_renew', 'period_unit', 'period_count',
            'last_billed_at', 'reminded_at', 'cancelled_at', 'note',
            'created_by', 'created_by_name', 'created_at', 'updated_at', 'billings',
        ]


class SubscriptionListSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    subscription_type_name = serializers.CharField(
        source='subscription_type.name', read_only=True, default='',
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')
    period_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )

    class Meta:
        model = Subscription
        fields = [
            'id', 'code', 'partner', 'partner_name', 'subscription_type',
            'subscription_type_name', 'status', 'status_display', 'start_date',
            'next_billing_date', 'end_date', 'quantity', 'price', 'period_amount',
            'tax_rate', 'currency', 'currency_code', 'auto_renew',
            'last_billed_at', 'reminded_at', 'created_at',
        ]


class SubscriptionWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField()
    subscription_type_id = serializers.IntegerField()
    start_date = serializers.DateField()
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, default=1,
    )
    end_date = serializers.DateField(required=False, allow_null=True)
    auto_renew = serializers.BooleanField(required=False, allow_null=True, default=None)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class SubscriptionUpdateSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    end_date = serializers.DateField(required=False, allow_null=True)
    auto_renew = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)