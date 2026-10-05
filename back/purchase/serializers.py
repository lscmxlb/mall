from rest_framework import serializers

from .models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderLog


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    unreceived_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            'id', 'sku', 'sku_code', 'product_title',
            'quantity', 'unit_price', 'amount',
            'received_quantity', 'unreceived_quantity',
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    items = PurchaseOrderItemSerializer(many=True, read_only=True)
    pending_approval = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrder
        fields = [
            'id', 'code', 'partner', 'partner_name', 'warehouse', 'warehouse_name',
            'status', 'status_display', 'order_date', 'expected_date',
            'total_amount', 'note', 'created_by_name',
            'confirmed_at', 'received_at', 'cancelled_at',
            'created_at', 'updated_at', 'items', 'pending_approval',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''

    def get_pending_approval(self, obj):
        """仅详情视图传入 include_approval 时输出（列表视图避免逐行查询）。"""
        if not self.context.get('include_approval'):
            return None
        from workflow.serializers_approval import ApprovalRecordSerializer
        from workflow.services import pending_approval_for
        record = pending_approval_for(obj)
        return ApprovalRecordSerializer(record).data if record else None


class PurchaseOrderListSerializer(PurchaseOrderSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta(PurchaseOrderSerializer.Meta):
        fields = [f for f in PurchaseOrderSerializer.Meta.fields if f != 'items'] + ['item_count']

    def get_item_count(self, obj):
        return obj.items.count()


class PurchaseOrderItemWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class PurchaseOrderWriteSerializer(serializers.Serializer):
    """创建/编辑入参：SKU/供应商/仓库的存在性在视图层解析后交服务层校验。"""

    partner_id = serializers.IntegerField(required=False)
    warehouse_id = serializers.IntegerField(required=False)
    order_date = serializers.DateField(required=False)
    expected_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    items = PurchaseOrderItemWriteSerializer(many=True, required=False)


class ReceiveItemSerializer(serializers.Serializer):
    item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class ReceiveSerializer(serializers.Serializer):
    items = ReceiveItemSerializer(many=True)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError('请提供收货明细')
        return value


class PurchaseOrderLogSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrderLog
        fields = ['id', 'action', 'description', 'username', 'created_at']

    def get_username(self, obj):
        return obj.user.username if obj.user else ''
