from rest_framework import serializers

from .models import CommissionRule, Settlement, SettlementEntry


class CommissionRuleSerializer(serializers.ModelSerializer):
    category_name = serializers.SerializerMethodField()

    class Meta:
        model = CommissionRule
        fields = ['id', 'name', 'category', 'category_name', 'rate', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

    def get_category_name(self, obj):
        return obj.category.name if obj.category else None

    def validate_rate(self, value):
        if value < 0 or value > 1:
            raise serializers.ValidationError('抽佣比例须在 0~1 之间（如 0.05=5%）')
        return value


class SettlementEntrySerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    type_label = serializers.CharField(source='get_type_display', read_only=True)
    settlement_number = serializers.SerializerMethodField()

    class Meta:
        model = SettlementEntry
        fields = [
            'id', 'merchant', 'merchant_name', 'order', 'order_number', 'type', 'type_label',
            'amount', 'commission', 'rate_snapshot', 'description',
            'settlement', 'settlement_number', 'created_at',
        ]

    def get_settlement_number(self, obj):
        return obj.settlement.number if obj.settlement_id else None


class SettlementListSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)

    class Meta:
        model = Settlement
        fields = [
            'id', 'number', 'merchant', 'merchant_name', 'period_start', 'period_end',
            'total_sales', 'platform_commission', 'refund_amount', 'settlement_amount',
            'status', 'created_at',
        ]


class SettlementDetailSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    entries = SettlementEntrySerializer(many=True, read_only=True)

    class Meta:
        model = Settlement
        fields = [
            'id', 'number', 'merchant', 'merchant_name', 'period_start', 'period_end',
            'total_sales', 'platform_commission', 'refund_amount', 'settlement_amount',
            'status', 'confirmed_at', 'paid_at', 'created_by', 'created_by_name',
            'notes', 'created_at', 'updated_at', 'entries',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by_id else None
