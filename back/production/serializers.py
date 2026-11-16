from decimal import Decimal

from rest_framework import serializers

from .models import (
    Bom,
    BomItem,
    Demand,
    DemandLine,
    Forecast,
    ForecastLine,
    ProductionOrder,
    ProductionOrderCost,
    ProductionOrderLine,
    ProductionOrderLog,
    Resource,
    ResourceAssignment,
)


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


class ProductionOrderLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    outstanding_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProductionOrderLine
        fields = [
            'id', 'sku', 'sku_code', 'product_title',
            'required_quantity', 'issued_quantity', 'outstanding_quantity',
        ]


class ProductionOrderSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    bom_code = serializers.CharField(source='bom.code', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    parent_order_code = serializers.CharField(source='parent_order.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    remaining_quantity = serializers.IntegerField(read_only=True)
    lines = ProductionOrderLineSerializer(many=True, read_only=True)
    sub_orders = serializers.SerializerMethodField()
    pending_approval = serializers.SerializerMethodField()

    class Meta:
        model = ProductionOrder
        fields = [
            'id', 'code', 'bom', 'bom_code', 'sku', 'sku_code', 'product_title',
            'quantity', 'warehouse', 'warehouse_name', 'status', 'status_display',
            'parent_order', 'parent_order_code', 'order_date', 'expected_date', 'note',
            'produced_quantity', 'waste_quantity', 'remaining_quantity',
            'posted', 'posting_note',
            'created_by_name', 'confirmed_at', 'started_at', 'completed_at', 'cancelled_at',
            'created_at', 'updated_at', 'lines', 'sub_orders', 'pending_approval',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''

    def get_pending_approval(self, obj):
        """仅详情/确认视图传入 include_approval 时输出（列表视图避免逐行查询）。"""
        if not self.context.get('include_approval'):
            return None
        from workflow.serializers_approval import ApprovalRecordSerializer
        from workflow.services import pending_approval_for
        record = pending_approval_for(obj)
        return ApprovalRecordSerializer(record).data if record else None

    def get_sub_orders(self, obj):
        return [
            {
                'id': sub.id, 'code': sub.code, 'sku_id': sub.sku_id,
                'sku_code': sub.sku.code, 'quantity': sub.quantity,
                'status': sub.status, 'status_display': sub.get_status_display(),
            }
            for sub in obj.sub_orders.select_related('sku').order_by('id')
        ]


class ProductionOrderListSerializer(ProductionOrderSerializer):
    line_count = serializers.SerializerMethodField()

    class Meta(ProductionOrderSerializer.Meta):
        fields = [
            f for f in ProductionOrderSerializer.Meta.fields
            if f not in ('lines', 'sub_orders')
        ] + ['line_count']

    def get_line_count(self, obj):
        return obj.lines.count()


class ProductionOrderWriteSerializer(serializers.Serializer):
    """创建/编辑入参：SKU/BOM/仓库存在性在视图层解析后交服务层校验。"""

    sku_id = serializers.IntegerField(required=False)
    bom_id = serializers.IntegerField(required=False)
    warehouse_id = serializers.IntegerField(required=False)
    quantity = serializers.IntegerField(min_value=1, required=False)
    order_date = serializers.DateField(required=False)
    expected_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class IssueItemSerializer(serializers.Serializer):
    line_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class IssueSerializer(serializers.Serializer):
    items = IssueItemSerializer(many=True)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError('请提供领料明细')
        return value


class ProduceSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=0, required=False, default=0)
    waste_quantity = serializers.IntegerField(min_value=0, required=False, default=0)
    remark = serializers.CharField(required=False, allow_blank=True, max_length=300)

    def validate(self, attrs):
        if not attrs.get('quantity') and not attrs.get('waste_quantity'):
            raise serializers.ValidationError('合格品与废品数量不能同时为 0')
        return attrs


class ProductionCostSerializer(serializers.ModelSerializer):
    cost_type_display = serializers.CharField(source='get_cost_type_display', read_only=True)
    username = serializers.SerializerMethodField()

    class Meta:
        model = ProductionOrderCost
        fields = ['id', 'cost_type', 'cost_type_display', 'amount', 'remark', 'username', 'created_at']

    def get_username(self, obj):
        return obj.created_by.username if obj.created_by else ''


class ProductionCostWriteSerializer(serializers.Serializer):
    """费用行入参：类型/金额/备注。"""

    cost_type = serializers.ChoiceField(
        choices=ProductionOrderCost.CostType.choices, required=False,
        default=ProductionOrderCost.CostType.LABOR,
    )
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    remark = serializers.CharField(required=False, allow_blank=True, max_length=300)


class ProductionOrderLogSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()

    class Meta:
        model = ProductionOrderLog
        fields = ['id', 'action', 'description', 'username', 'created_at']

    def get_username(self, obj):
        return obj.user.username if obj.user else ''


# ---------------------------------------------------------------- M4-1 生产计划

class DemandLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)

    class Meta:
        model = DemandLine
        fields = ['id', 'sku', 'sku_code', 'product_title', 'quantity', 'required_date', 'note']


class DemandSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, default='')
    created_by_name = serializers.SerializerMethodField()
    lines = DemandLineSerializer(many=True, read_only=True)

    class Meta:
        model = Demand
        fields = [
            'id', 'code', 'demand_date', 'warehouse', 'warehouse_name',
            'status', 'status_display', 'note', 'created_by_name',
            'created_at', 'updated_at', 'lines',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class DemandListSerializer(DemandSerializer):
    line_count = serializers.SerializerMethodField()

    class Meta(DemandSerializer.Meta):
        fields = [f for f in DemandSerializer.Meta.fields if f != 'lines'] + ['line_count']

    def get_line_count(self, obj):
        return obj.lines.count()


class DemandLineWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    required_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class DemandWriteSerializer(serializers.Serializer):
    demand_date = serializers.DateField(required=False, allow_null=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = DemandLineWriteSerializer(many=True, required=False)


class ForecastLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)

    class Meta:
        model = ForecastLine
        fields = ['id', 'sku', 'sku_code', 'product_title', 'quantity', 'note']


class ForecastSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    lines = ForecastLineSerializer(many=True, read_only=True)

    class Meta:
        model = Forecast
        fields = [
            'id', 'code', 'period_start', 'period_end', 'status', 'status_display',
            'note', 'created_by_name', 'created_at', 'updated_at', 'lines',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class ForecastListSerializer(ForecastSerializer):
    line_count = serializers.SerializerMethodField()

    class Meta(ForecastSerializer.Meta):
        fields = [f for f in ForecastSerializer.Meta.fields if f != 'lines'] + ['line_count']

    def get_line_count(self, obj):
        return obj.lines.count()


class ForecastLineWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class ForecastWriteSerializer(serializers.Serializer):
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = ForecastLineWriteSerializer(many=True, required=False)


class ResourceSerializer(serializers.ModelSerializer):
    resource_type_display = serializers.CharField(source='get_resource_type_display', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, default='')
    assignment_count = serializers.SerializerMethodField()

    class Meta:
        model = Resource
        fields = [
            'id', 'code', 'name', 'resource_type', 'resource_type_display',
            'daily_capacity', 'warehouse', 'warehouse_name', 'is_active',
            'note', 'assignment_count', 'created_at', 'updated_at',
        ]

    def get_assignment_count(self, obj):
        return obj.assignments.count()


class ResourceWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    daily_capacity = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    resource_type = serializers.CharField(required=False, allow_blank=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    is_active = serializers.BooleanField(required=False)


class ResourceAssignmentSerializer(serializers.ModelSerializer):
    resource_code = serializers.CharField(source='resource.code', read_only=True)
    order_code = serializers.CharField(source='order.code', read_only=True)
    sku_code = serializers.CharField(source='order.sku.code', read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ResourceAssignment
        fields = [
            'id', 'resource', 'resource_code', 'order', 'order_code', 'sku_code',
            'start_date', 'end_date', 'hours_per_day', 'note', 'created_by_name', 'created_at',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class ResourceAssignWriteSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    hours_per_day = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
