from rest_framework import serializers

from .models import (
    AttributeSet, AttributeSetInstance, Cost, CostDetail, CostElement, CostQueue,
    CostType, InOut, InOutConfirm, InOutConfirmLine, InOutLine, Inventory,
    InventoryLine, Locator, Lot, Movement, MovementConfirm, MovementConfirmLine,
    MovementLine, Replenish, ReplenishSuggestion, StockMovement, Warehouse,
    WarehouseAcct, WarehouseGoods,
)


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = '__all__'


class LocatorSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)

    class Meta:
        model = Locator
        fields = '__all__'


class LotSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)

    class Meta:
        model = Lot
        fields = '__all__'


class AttributeSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeSet
        fields = '__all__'


class AttributeSetInstanceSerializer(serializers.ModelSerializer):
    attribute_set_name = serializers.CharField(source='attribute_set.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)

    class Meta:
        model = AttributeSetInstance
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


class InOutLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    locator_code = serializers.CharField(source='locator.code', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)
    attribute_instance_code = serializers.CharField(source='attribute_instance.code', read_only=True)
    remaining_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = InOutLine
        fields = '__all__'


class InOutSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    io_type_display = serializers.CharField(source='get_io_type_display', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    lines = InOutLineSerializer(many=True, read_only=True)
    total_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = InOut
        fields = '__all__'


class InventoryLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    locator_code = serializers.CharField(source='locator.code', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)
    difference = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryLine
        fields = '__all__'


class InventorySerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    lines = InventoryLineSerializer(many=True, read_only=True)

    class Meta:
        model = Inventory
        fields = '__all__'


class MovementLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    from_locator_code = serializers.CharField(source='from_locator.code', read_only=True)
    to_locator_code = serializers.CharField(source='to_locator.code', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)
    remaining_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = MovementLine
        fields = '__all__'


class MovementSerializer(serializers.ModelSerializer):
    from_warehouse_name = serializers.CharField(source='from_warehouse.name', read_only=True)
    to_warehouse_name = serializers.CharField(source='to_warehouse.name', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    lines = MovementLineSerializer(many=True, read_only=True)

    class Meta:
        model = Movement
        fields = '__all__'


class InOutConfirmLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='inout_line.sku.code', read_only=True)

    class Meta:
        model = InOutConfirmLine
        fields = '__all__'


class InOutConfirmSerializer(serializers.ModelSerializer):
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    lines = InOutConfirmLineSerializer(many=True, read_only=True)

    class Meta:
        model = InOutConfirm
        fields = '__all__'


class MovementConfirmLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='movement_line.sku.code', read_only=True)

    class Meta:
        model = MovementConfirmLine
        fields = '__all__'


class MovementConfirmSerializer(serializers.ModelSerializer):
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    lines = MovementConfirmLineSerializer(many=True, read_only=True)

    class Meta:
        model = MovementConfirm
        fields = '__all__'


class CostSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    lot_code = serializers.CharField(source='lot.code', read_only=True)

    class Meta:
        model = Cost
        fields = '__all__'


class CostDetailSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='cost.sku.code', read_only=True)
    warehouse_name = serializers.CharField(source='cost.warehouse.name', read_only=True)
    biz_ref = serializers.CharField(source='movement.biz_ref', read_only=True)
    biz_type = serializers.CharField(source='movement.biz_type', read_only=True)

    class Meta:
        model = CostDetail
        fields = '__all__'


class CostQueueSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostQueue
        fields = '__all__'


class CostTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostType
        fields = '__all__'


class CostElementSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostElement
        fields = '__all__'


class WarehouseAcctSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)

    class Meta:
        model = WarehouseAcct
        fields = '__all__'


class ReplenishSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)

    class Meta:
        model = Replenish
        fields = '__all__'


class ReplenishSuggestionSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_name = serializers.CharField(source='sku.product.title', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ReplenishSuggestion
        fields = '__all__'
