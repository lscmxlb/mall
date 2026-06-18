from rest_framework import serializers
from .models import Warehouse, WarehouseGoods


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = '__all__'


class WarehouseGoodsSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True)
    sku_display = serializers.SerializerMethodField()

    class Meta:
        model = WarehouseGoods
        fields = '__all__'

    def get_sku_display(self, obj):
        if obj.sku:
            return str(obj.sku)
        return ''
