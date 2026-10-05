from decimal import Decimal

from rest_framework import serializers

from .models import Bom, BomItem


class BomItemSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    effective_quantity = serializers.DecimalField(max_digits=14, decimal_places=4, read_only=True)

    class Meta:
        model = BomItem
        fields = [
            'id', 'sku', 'sku_code', 'product_title',
            'quantity', 'loss_rate', 'effective_quantity',
        ]


class BomSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    items = BomItemSerializer(many=True, read_only=True)

    class Meta:
        model = Bom
        fields = [
            'id', 'code', 'sku', 'sku_code', 'product_title',
            'version', 'status', 'status_display', 'remark',
            'created_by_name', 'activated_at', 'created_at', 'updated_at', 'items',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class BomListSerializer(BomSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta(BomSerializer.Meta):
        fields = [f for f in BomSerializer.Meta.fields if f != 'items'] + ['item_count']

    def get_item_count(self, obj):
        return obj.items.count()


class BomItemWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal('0.0001'))
    loss_rate = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False,
    )


class BomWriteSerializer(serializers.Serializer):
    """创建/编辑入参：SKU 存在性在视图层解析后交服务层校验。"""

    sku_id = serializers.IntegerField(required=False)
    remark = serializers.CharField(required=False, allow_blank=True, max_length=300)
    items = BomItemWriteSerializer(many=True, required=False)
