from rest_framework import serializers

from .models import Store


class StoreSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Store
        fields = '__all__'


class StoreBriefSerializer(serializers.ModelSerializer):
    """C 端门店摘要（自提点选择/订单详情）。"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    full_address = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            'id', 'name', 'code', 'phone', 'province', 'city', 'district', 'address',
            'business_hours', 'status', 'status_display', 'is_pickup_point', 'full_address',
        ]

    def get_full_address(self, obj):
        return ' '.join(p for p in [obj.province, obj.city, obj.district, obj.address] if p)


class StoreListingAdminSerializer(serializers.Serializer):
    """门店商品管理行（商品 + 该门店 listing 状态）。"""
    product_id = serializers.IntegerField()
    title = serializers.CharField()
    summary = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    status_display = serializers.CharField()
    listing_status = serializers.CharField()
    sort_order = serializers.IntegerField()
    price_min = serializers.DecimalField(max_digits=10, decimal_places=2)
    price_max = serializers.DecimalField(max_digits=10, decimal_places=2)
    stock = serializers.IntegerField()
    has_specs = serializers.BooleanField()
