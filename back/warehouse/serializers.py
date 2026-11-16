from rest_framework import serializers
from .models import StockMovement, Warehouse, WarehouseGoods


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = '__all__'


class WarehouseGoodsSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    locator_code = serializers.CharField(source='locator.code', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)
    attribute_instance_code = serializers.CharField(source='attribute_instance.code', read_only=True)
    sku_display = serializers.SerializerMethodField()

    class Meta:
        model = WarehouseGoods
        fields = '__all__'

    def get_sku_display(self, obj):
        if obj.sku:
            return str(obj.sku)
        return ''


class StockMovementSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source='sku.product_id', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    locator_code = serializers.CharField(source='locator.code', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)
    attribute_instance_code = serializers.CharField(source='attribute_instance.code', read_only=True)
    biz_type_display = serializers.CharField(source='get_biz_type_display', read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            'id', 'sku', 'sku_code', 'product_id', 'product_name',
            'warehouse', 'warehouse_name', 'locator', 'locator_code',
            'lot', 'lot_code', 'attribute_instance', 'attribute_instance_code', 'serial_no',
            'biz_type', 'biz_type_display',
            'quantity', 'locked_quantity',
            'before_quantity', 'after_quantity', 'before_locked', 'after_locked',
            'biz_ref', 'unit_cost', 'operator', 'remark', 'created_at',
        ]
