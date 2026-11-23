from rest_framework import serializers

from .models import Region, RegionProduct, RegionStore


class RegionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Region
        fields = [
            'id', 'name', 'code', 'cities', 'is_default', 'default_store',
            'split_account_id', 'deposit_custodian_account_id', 'ysepay_merc_id',
            'split_open', 'split_fee_merc_id', 'status', 'remark',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class RegionStoreSerializer(serializers.ModelSerializer):
    store_name = serializers.CharField(source='store.name', read_only=True)

    class Meta:
        model = RegionStore
        fields = [
            'id', 'region', 'store', 'store_name', 'is_default', 'status',
            'sort_order', 'created_at',
        ]
        read_only_fields = ['created_at']


class RegionProductSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True)

    class Meta:
        model = RegionProduct
        fields = [
            'id', 'region', 'product', 'product_name', 'is_available',
            'price_override', 'sort_order', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']