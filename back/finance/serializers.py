from rest_framework import serializers

from .models import (
    AccountingProfile,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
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
