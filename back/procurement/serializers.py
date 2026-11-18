from decimal import Decimal

from rest_framework import serializers

from .models import (
    InvoiceBatch,
    InvoiceBatchLine,
    MatchInv,
    MatchPO,
    RfQ,
    RfQInvite,
    RfQLine,
    RfQResponse,
    RfQResponseLine,
    RfQResponseTier,
    Requisition,
    RequisitionLine,
)


# ---------------------------------------------------------------------------
# 采购申请
# ---------------------------------------------------------------------------

class RequisitionLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    amount = serializers.DecimalField(max_digits=24, decimal_places=6, read_only=True)

    class Meta:
        model = RequisitionLine
        fields = [
            'id', 'sku', 'sku_code', 'product_title', 'quantity', 'uom', 'uom_symbol',
            'estimated_price', 'amount', 'note',
        ]


class RequisitionSerializer(serializers.ModelSerializer):
    requester_name = serializers.SerializerMethodField()
    department_name = serializers.CharField(source='department.name', read_only=True, default='')
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, default='')
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    lines = RequisitionLineSerializer(many=True, read_only=True)
    purchase_order_code = serializers.CharField(source='purchase_order.code', read_only=True, default='')
    pending_approval = serializers.SerializerMethodField()

    class Meta:
        model = Requisition
        fields = [
            'id', 'code', 'requester', 'requester_name', 'department', 'department_name',
            'org', 'org_name', 'warehouse', 'warehouse_name', 'partner', 'partner_name',
            'status', 'status_display', 'required_date', 'total_estimated_amount', 'note',
            'purchase_order', 'purchase_order_code',
            'submitted_at', 'approved_at', 'converted_at', 'cancelled_at',
            'created_at', 'updated_at', 'lines', 'pending_approval',
        ]

    def get_requester_name(self, obj):
        return obj.requester.username if obj.requester else ''

    def get_pending_approval(self, obj):
        if not self.context.get('include_approval'):
            return None
        from workflow.serializers_approval import ApprovalRecordSerializer
        from workflow.services import pending_approval_for
        record = pending_approval_for(obj)
        return ApprovalRecordSerializer(record).data if record else None


class RequisitionListSerializer(RequisitionSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta(RequisitionSerializer.Meta):
        fields = [f for f in RequisitionSerializer.Meta.fields if f != 'lines'] + ['item_count']

    def get_item_count(self, obj):
        return obj.lines.count()


class RequisitionItemWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal('0.0001'),
    )
    estimated_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, min_value=0, required=False,
    )
    uom_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class RequisitionWriteSerializer(serializers.Serializer):
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    required_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    items = RequisitionItemWriteSerializer(many=True, required=False)


class RequisitionConvertSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


# ---------------------------------------------------------------------------
# 询价
# ---------------------------------------------------------------------------

class RfQLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    quote_count = serializers.IntegerField(source='quotes.count', read_only=True)

    class Meta:
        model = RfQLine
        fields = [
            'id', 'sku', 'sku_code', 'product_title', 'quantity', 'uom', 'uom_symbol',
            'target_price', 'required_date', 'note', 'quote_count',
        ]


class RfQInviteSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)

    class Meta:
        model = RfQInvite
        fields = ['id', 'partner', 'partner_name', 'note', 'invited_at']


class RfQTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = RfQResponseTier
        fields = ['id', 'min_quantity', 'max_quantity', 'unit_price', 'lead_time_days', 'note']


class RfQResponseLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='rfq_line.sku.code', read_only=True)
    sku_name = serializers.CharField(source='rfq_line.sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='rfq_line.uom.symbol', read_only=True, default='')
    amount = serializers.DecimalField(max_digits=24, decimal_places=6, read_only=True)
    tiers = RfQTierSerializer(many=True, read_only=True)

    class Meta:
        model = RfQResponseLine
        fields = [
            'id', 'rfq_line', 'sku_code', 'sku_name', 'uom_symbol',
            'quantity', 'unit_price', 'lead_time_days', 'amount', 'note', 'tiers',
        ]


class RfQResponseSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    lines = RfQResponseLineSerializer(many=True, read_only=True)

    class Meta:
        model = RfQResponse
        fields = [
            'id', 'rfq', 'partner', 'partner_name', 'status', 'status_display',
            'valid_until', 'total_amount', 'note', 'submitted_at',
            'created_at', 'updated_at', 'lines',
        ]


class RfQSerializer(serializers.ModelSerializer):
    requisition_code = serializers.CharField(source='requisition.code', read_only=True, default='')
    buyer_name = serializers.SerializerMethodField()
    department_name = serializers.CharField(source='department.name', read_only=True, default='')
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, default='')
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    awarded_response_id = serializers.IntegerField(read_only=True)
    awarded_partner_name = serializers.CharField(
        source='awarded_response.partner.name', read_only=True, default='',
    )
    purchase_order_code = serializers.CharField(source='purchase_order.code', read_only=True, default='')
    lines = RfQLineSerializer(many=True, read_only=True)
    invites = RfQInviteSerializer(many=True, read_only=True)
    responses = RfQResponseSerializer(many=True, read_only=True)

    class Meta:
        model = RfQ
        fields = [
            'id', 'code', 'requisition', 'requisition_code', 'buyer', 'buyer_name',
            'department', 'department_name', 'org', 'org_name', 'warehouse', 'warehouse_name',
            'currency', 'currency_code', 'status', 'status_display', 'due_date', 'note',
            'awarded_response_id', 'awarded_partner_name', 'purchase_order',
            'purchase_order_code', 'sent_at', 'awarded_at', 'converted_at', 'cancelled_at',
            'created_at', 'updated_at', 'lines', 'invites', 'responses',
        ]

    def get_buyer_name(self, obj):
        return obj.buyer.username if obj.buyer else ''


class RfQListSerializer(RfQSerializer):
    item_count = serializers.SerializerMethodField()
    response_count = serializers.SerializerMethodField()

    class Meta(RfQSerializer.Meta):
        fields = [
            f for f in RfQSerializer.Meta.fields
            if f not in ('lines', 'invites', 'responses')
        ] + ['item_count', 'response_count']

    def get_item_count(self, obj):
        return obj.lines.count()

    def get_response_count(self, obj):
        return obj.responses.count()


class RfQLineWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4, min_value=0)
    uom_id = serializers.IntegerField(required=False, allow_null=True)
    target_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, min_value=0, required=False, allow_null=True,
    )
    required_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class RfQWriteSerializer(serializers.Serializer):
    requisition_id = serializers.IntegerField(required=False, allow_null=True)
    supplier_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, allow_empty=True,
    )
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = RfQLineWriteSerializer(many=True, required=False)


class RfQTierWriteSerializer(serializers.Serializer):
    min_quantity = serializers.DecimalField(max_digits=18, decimal_places=4, min_value=0)
    max_quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=0, required=False, allow_null=True,
    )
    unit_price = serializers.DecimalField(max_digits=18, decimal_places=6, min_value=0)
    lead_time_days = serializers.IntegerField(min_value=0, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class RfQResponseLineWriteSerializer(serializers.Serializer):
    rfq_line_id = serializers.IntegerField()
    unit_price = serializers.DecimalField(max_digits=18, decimal_places=6, min_value=0)
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=0, required=False,
    )
    lead_time_days = serializers.IntegerField(min_value=0, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    tiers = RfQTierWriteSerializer(many=True, required=False, allow_empty=True)


class RfQResponseWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField()
    valid_until = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    items = RfQResponseLineWriteSerializer(many=True)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError('报价单至少需要一条明细')
        return value


class RfQAwardSerializer(serializers.Serializer):
    response_id = serializers.IntegerField()


# ---------------------------------------------------------------------------
# M3-3 三单匹配 / 批量发票 / 采购退货
# ---------------------------------------------------------------------------

class MatchPOSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='purchase_order_item.sku.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = MatchPO
        fields = [
            'id', 'invoice_line', 'purchase_order_item', 'sku_code',
            'ordered_quantity', 'received_quantity', 'invoiced_quantity', 'quantity_diff',
            'po_unit_price', 'invoice_unit_price', 'price_diff_amount',
            'status', 'status_display', 'note', 'created_at',
        ]
        read_only_fields = fields


class MatchInvSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = MatchInv
        fields = [
            'id', 'invoice_line', 'inout_line', 'received_quantity', 'invoiced_quantity',
            'quantity_diff', 'amount_diff', 'status', 'status_display', 'note', 'created_at',
        ]
        read_only_fields = fields


class InvoiceBatchLineSerializer(serializers.ModelSerializer):
    invoice_doc_no = serializers.CharField(source='invoice.doc_no', read_only=True)
    invoice_total = serializers.SerializerMethodField()
    invoice_status = serializers.CharField(source='invoice.doc_status', read_only=True)

    class Meta:
        model = InvoiceBatchLine
        fields = [
            'id', 'invoice', 'invoice_doc_no', 'invoice_total', 'invoice_status',
            'amount', 'created_at',
        ]
        read_only_fields = fields

    def get_invoice_total(self, obj):
        return str(obj.invoice.total_amount)


class InvoiceBatchSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    lines = InvoiceBatchLineSerializer(many=True, read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    invoice_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = InvoiceBatch
        fields = [
            'id', 'doc_no', 'partner', 'partner_name', 'doc_date', 'description',
            'total_amount', 'invoice_count', 'doc_status', 'doc_status_display',
            'posted', 'posting_note', 'org', 'created_by', 'completed_at',
            'created_at', 'updated_at', 'lines',
        ]
        read_only_fields = [
            'id', 'doc_no', 'doc_status', 'posted', 'posting_note', 'created_by',
            'completed_at', 'created_at', 'updated_at', 'total_amount',
        ]


class InvoiceBatchWriteSerializer(serializers.Serializer):
    invoice_ids = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False,
    )
    doc_date = serializers.DateField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PurchaseReturnLineWriteSerializer(serializers.Serializer):
    line_id = serializers.IntegerField()
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal('0.0001'),
    )


class PurchaseReturnWriteSerializer(serializers.Serializer):
    lines = PurchaseReturnLineWriteSerializer(many=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False, allow_null=True)
    return_stock = serializers.BooleanField(required=False, default=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    partner_ref = serializers.CharField(required=False, allow_blank=True, max_length=64)

    def validate_lines(self, value):
        if not value:
            raise serializers.ValidationError('请提供退货明细')
        return value
