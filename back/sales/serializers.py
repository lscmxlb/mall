from decimal import Decimal

from rest_framework import serializers

from accounting.models import Invoice, InvoiceLine

from .models import (
    InvoiceSchedule, Quotation, QuotationLine, SalesOrder, SalesOrderItem, SalesOrderLog,
)


class QuotationLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    uom_name = serializers.CharField(source='uom.name', read_only=True, default='')
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)

    class Meta:
        model = QuotationLine
        fields = [
            'id', 'line_no', 'sku', 'sku_code', 'product_title',
            'quantity', 'uom', 'uom_name', 'uom_symbol', 'qty_entered', 'qty_converted',
            'unit_price', 'discount_percent', 'tax_rate', 'description', 'amount',
        ]


class QuotationSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    price_list_name = serializers.CharField(source='price_list.name', read_only=True, default='')
    payment_term_name = serializers.CharField(source='payment_term.name', read_only=True, default='')
    salesperson_name = serializers.CharField(source='salesperson.username', read_only=True, default='')
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True, default='')
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default='')
    converted_order_code = serializers.CharField(
        source='converted_order.code', read_only=True, default='',
    )
    lines = QuotationLineSerializer(many=True, read_only=True)

    class Meta:
        model = Quotation
        fields = [
            'id', 'code', 'partner', 'partner_name', 'doc_date', 'valid_until',
            'status', 'status_display', 'doc_status', 'doc_status_display',
            'currency', 'currency_code', 'conversion_rate', 'price_list', 'price_list_name',
            'payment_term', 'payment_term_name', 'salesperson', 'salesperson_name',
            'warehouse', 'warehouse_name', 'total_amount', 'note', 'created_by_name',
            'converted_order', 'converted_order_code', 'accepted_at', 'cancelled_at',
            'created_at', 'updated_at', 'lines',
        ]


class QuotationListSerializer(QuotationSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta(QuotationSerializer.Meta):
        fields = [f for f in QuotationSerializer.Meta.fields if f != 'lines'] + ['item_count']

    def get_item_count(self, obj):
        return obj.lines.count()


class SalesOrderItemSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    uom_name = serializers.CharField(source='uom.name', read_only=True, default='')
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    effective_unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, read_only=True,
    )
    undelivered_quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, read_only=True,
    )
    uninvoiced_quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, read_only=True,
    )

    class Meta:
        model = SalesOrderItem
        fields = [
            'id', 'line_no', 'sku', 'sku_code', 'product_title',
            'quantity', 'uom', 'uom_name', 'uom_symbol', 'qty_entered', 'qty_converted',
            'unit_price', 'effective_unit_price', 'discount_percent', 'tax_rate',
            'delivered_quantity', 'invoiced_quantity', 'undelivered_quantity',
            'uninvoiced_quantity', 'description', 'amount',
        ]


class SalesOrderSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    source_type_display = serializers.CharField(source='get_source_type_display', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    price_list_name = serializers.CharField(source='price_list.name', read_only=True, default='')
    payment_term_name = serializers.CharField(source='payment_term.name', read_only=True, default='')
    salesperson_name = serializers.CharField(source='salesperson.username', read_only=True, default='')
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default='')
    quotation_code = serializers.CharField(source='source_quotation.code', read_only=True, default='')
    items = SalesOrderItemSerializer(many=True, read_only=True)
    invoices = serializers.SerializerMethodField()

    class Meta:
        model = SalesOrder
        fields = [
            'id', 'code', 'partner', 'partner_name', 'warehouse', 'warehouse_name',
            'status', 'status_display', 'doc_status', 'doc_status_display',
            'source_type', 'source_type_display', 'quotation_code',
            'order_date', 'delivery_date', 'currency', 'currency_code', 'conversion_rate',
            'price_list', 'price_list_name', 'payment_term', 'payment_term_name',
            'salesperson', 'salesperson_name', 'total_amount', 'note', 'created_by_name',
            'confirmed_at', 'delivered_at', 'invoiced_at', 'closed_at', 'cancelled_at',
            'created_at', 'updated_at', 'items', 'invoices',
        ]

    def get_invoices(self, obj):
        return [
            {
                'id': invoice.id,
                'doc_no': invoice.doc_no,
                'doc_date': invoice.doc_date.isoformat() if invoice.doc_date else '',
                'doc_status': invoice.doc_status,
                'posted': invoice.posted,
                'total_amount': str(invoice.total_amount),
            }
            for invoice in obj.invoices.all()
        ]


class SalesOrderListSerializer(SalesOrderSerializer):
    item_count = serializers.SerializerMethodField()

    class Meta(SalesOrderSerializer.Meta):
        fields = [f for f in SalesOrderSerializer.Meta.fields if f not in ('items', 'invoices')] + [
            'item_count',
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class SalesOrderLogSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()

    class Meta:
        model = SalesOrderLog
        fields = ['id', 'action', 'description', 'username', 'created_at']

    def get_username(self, obj):
        return obj.user.username if obj.user else ''


class SalesLineWriteSerializer(serializers.Serializer):
    """报价/订单明细入参：quantity 为基本单位；或 uom_id + qty_entered 折算。"""

    sku_id = serializers.IntegerField()
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=0, required=False,
    )
    unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, min_value=0, required=False,
    )
    discount_percent = serializers.DecimalField(
        max_digits=9, decimal_places=4, min_value=0, max_value=100, required=False,
    )
    tax_rate = serializers.DecimalField(
        max_digits=6, decimal_places=4, min_value=0, max_value=1, required=False,
    )
    uom_id = serializers.IntegerField(required=False)
    qty_entered = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=0, required=False,
    )
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)

    def validate(self, attrs):
        if attrs.get('uom_id') and attrs.get('qty_entered') is None:
            raise serializers.ValidationError('指定计量单位时请提供 qty_entered')
        if not attrs.get('uom_id') and attrs.get('quantity') is None:
            raise serializers.ValidationError('请提供 quantity（基本单位）或 uom_id + qty_entered')
        return attrs


class QuotationWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(required=False)
    doc_date = serializers.DateField(required=False)
    valid_until = serializers.DateField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False)
    price_list_id = serializers.IntegerField(required=False, allow_null=True)
    payment_term_id = serializers.IntegerField(required=False, allow_null=True)
    salesperson_id = serializers.IntegerField(required=False, allow_null=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = SalesLineWriteSerializer(many=True, required=False)


class SalesOrderWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(required=False)
    warehouse_id = serializers.IntegerField(required=False)
    order_date = serializers.DateField(required=False)
    delivery_date = serializers.DateField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False)
    conversion_rate = serializers.DecimalField(
        max_digits=18, decimal_places=8, min_value=0, required=False,
    )
    price_list_id = serializers.IntegerField(required=False, allow_null=True)
    payment_term_id = serializers.IntegerField(required=False, allow_null=True)
    salesperson_id = serializers.IntegerField(required=False, allow_null=True)
    source_type = serializers.ChoiceField(choices=SalesOrder.SourceType.choices, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = SalesLineWriteSerializer(many=True, required=False)


class DeliveryItemSerializer(serializers.Serializer):
    item_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4, min_value=Decimal('0.0001'))


class DeliverySerializer(serializers.Serializer):
    items = DeliveryItemSerializer(many=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError('请提供出库明细')
        return value


class QuotationConvertSerializer(serializers.Serializer):
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    order_date = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class SalesInvoiceItemSerializer(serializers.Serializer):
    item_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4, min_value=Decimal('0.0001'))


class SalesInvoiceSerializer(serializers.Serializer):
    items = SalesInvoiceItemSerializer(many=True, required=False)
    doc_date = serializers.DateField(required=False)
    tax_rate = serializers.DecimalField(
        max_digits=6, decimal_places=4, min_value=0, max_value=1, required=False,
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class SalesReturnWriteSerializer(serializers.Serializer):
    """销售退货入参：按发票行部分/全部退货。"""

    class LineSerializer(serializers.Serializer):
        line_id = serializers.IntegerField()
        quantity = serializers.DecimalField(
            max_digits=18, decimal_places=4, min_value=Decimal('0.0001'),
        )

    lines = LineSerializer(many=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False)
    return_stock = serializers.BooleanField(required=False, default=True)
    complete = serializers.BooleanField(required=False, default=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)

    def validate_lines(self, value):
        if not value:
            raise serializers.ValidationError('请提供退货明细')
        return value


class SalesReturnInvoiceLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True, default='')
    net_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    returned_quantity = serializers.SerializerMethodField()
    returnable_quantity = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceLine
        fields = [
            'id', 'line_no', 'product', 'product_name', 'sku', 'sku_code', 'description',
            'quantity', 'unit_price', 'tax_rate', 'net_amount', 'tax_amount',
            'returned_quantity', 'returnable_quantity',
        ]

    def get_returned_quantity(self, obj):
        from .services import returned_quantity

        return str(returned_quantity(obj.invoice, obj))

    def get_returnable_quantity(self, obj):
        from .services import returned_quantity

        return str(obj.quantity - returned_quantity(obj.invoice, obj))


class SalesReturnInvoiceSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    sales_order_code = serializers.CharField(source='sales_order.code', read_only=True, default='')
    return_of_doc_no = serializers.CharField(source='return_of.doc_no', read_only=True, default='')
    refund_payable_code = serializers.CharField(
        source='refund_payable.code', read_only=True, default='',
    )
    refund_payable_id = serializers.IntegerField(read_only=True)
    net_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    total_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    lines = SalesReturnInvoiceLineSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'doc_no', 'direction', 'doc_date', 'partner', 'partner_name',
            'currency', 'currency_code', 'sales_order', 'sales_order_code',
            'is_return', 'return_of', 'return_of_doc_no', 'return_ar_adjusted',
            'refund_payable_id', 'refund_payable_code', 'description',
            'doc_status', 'doc_status_display', 'posted',
            'net_amount', 'tax_amount', 'total_amount', 'lines',
            'created_at', 'updated_at',
        ]


class InvoiceScheduleSerializer(serializers.ModelSerializer):
    """分期开票计划行（读侧）。"""

    order_code = serializers.CharField(source='order.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    basis_display = serializers.CharField(source='get_basis_display', read_only=True)
    invoice_no = serializers.CharField(
        source='invoiced_invoice.doc_no', read_only=True, default='',
    )

    class Meta:
        model = InvoiceSchedule
        fields = [
            'id', 'order', 'order_code', 'seq', 'planned_date', 'title',
            'basis', 'basis_display', 'percent', 'line_plan', 'status',
            'status_display', 'invoice_no', 'note', 'created_at', 'updated_at',
        ]
        read_only_fields = fields


class InvoiceScheduleSetSerializer(serializers.Serializer):
    """分期开票计划入参：rows 为各期计划，replace 控制是否清理未终结旧行。"""

    class RowSerializer(serializers.Serializer):
        planned_date = serializers.DateField()
        title = serializers.CharField(required=False, allow_blank=True, max_length=100)
        note = serializers.CharField(required=False, allow_blank=True, max_length=300)
        percent = serializers.DecimalField(
            max_digits=9, decimal_places=4, required=False, allow_null=True,
        )
        line_plan = serializers.ListField(required=False, allow_null=True)

        def validate_line_plan(self, value):
            entries = []
            for entry in (value or []):
                if not isinstance(entry, dict):
                    raise serializers.ValidationError('里程碑格式应为 {"item_id":1,"quantity":"10"}')
                if entry.get('item_id') is None:
                    raise serializers.ValidationError('里程碑缺少 item_id')
                quantity = Decimal(str(entry.get('quantity') or 0))
                if quantity <= 0:
                    raise serializers.ValidationError('里程碑数量必须大于 0')
                entries.append({
                    'item_id': entry['item_id'],
                    'quantity': str(quantity.quantize(Decimal('0.0001'))),
                })
            return entries

    rows = RowSerializer(many=True)
    replace = serializers.BooleanField(required=False, default=True)

    def validate_rows(self, value):
        if not value:
            raise serializers.ValidationError('请提供至少一期开票计划')
        return value
