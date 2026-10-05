from rest_framework import serializers

from .models import (
    AccountingProfile,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    PayablePayment,
    TaxRate,
)


class AccountingProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingProfile
        fields = [
            'status', 'open_date', 'taxpayer_type', 'currency', 'costing_method',
            'opened_at', 'updated_at',
        ]
        read_only_fields = ['status', 'opened_at']


class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = ['id', 'code', 'name', 'rate', 'taxpayer_type', 'is_active', 'sort']


class OpeningInventoryItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningInventoryItem
        fields = ['id', 'warehouse', 'product', 'sku', 'quantity', 'unit_cost', 'created_at']


class OpeningReceivablePayableSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)

    class Meta:
        model = OpeningReceivablePayable
        fields = ['id', 'direction', 'partner', 'partner_name', 'amount', 'note', 'created_at']


class OpeningFundItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningFundItem
        fields = ['id', 'category', 'account_name', 'amount', 'note', 'created_at']


class PayablePaymentSerializer(serializers.ModelSerializer):
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    operator_name = serializers.SerializerMethodField()

    class Meta:
        model = PayablePayment
        fields = ['id', 'payable', 'amount', 'method', 'method_display', 'paid_at', 'operator_name', 'note', 'created_at']

    def get_operator_name(self, obj):
        return obj.operator.username if obj.operator else ''


class PayableSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    purchase_code = serializers.CharField(source='purchase_order.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Payable
        fields = [
            'id', 'code', 'partner', 'partner_name', 'purchase_order', 'purchase_code',
            'amount', 'paid_amount', 'outstanding', 'status', 'status_display',
            'due_date', 'note', 'created_at', 'updated_at',
        ]


class PayableDetailSerializer(PayableSerializer):
    payments = PayablePaymentSerializer(many=True, read_only=True)

    class Meta(PayableSerializer.Meta):
        fields = PayableSerializer.Meta.fields + ['payments']


class PayablePaySerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    method = serializers.ChoiceField(choices=PayablePayment.METHOD_CHOICES, required=False, default='bank')
    paid_at = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
