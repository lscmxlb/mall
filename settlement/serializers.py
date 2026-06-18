from rest_framework import serializers
from .models import CommissionRule, Settlement, Transaction


class CommissionRuleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = CommissionRule
        fields = '__all__'


class SettlementListSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)

    class Meta:
        model = Settlement
        fields = [
            'id', 'merchant', 'merchant_name', 'period_start', 'period_end',
            'total_sales', 'platform_commission', 'refund_amount', 'settlement_amount',
            'status', 'created_at',
        ]


class SettlementDetailSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = Settlement
        fields = '__all__'


class TransactionSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = Transaction
        fields = '__all__'
