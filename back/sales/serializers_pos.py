"""M3-5 POS 收银序列化器。"""
from rest_framework import serializers

from .models import PosOrder, PosOrderLine, PosPayment, PosShift, PosTerminal


class PosTerminalSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    price_list_code = serializers.CharField(
        source='price_list.code', read_only=True, default='',
    )
    customer_name = serializers.CharField(
        source='customer.name', read_only=True, default='',
    )
    currency_code = serializers.CharField(
        source='currency.code', read_only=True, default='',
    )

    class Meta:
        model = PosTerminal
        fields = [
            'id', 'code', 'name', 'warehouse', 'warehouse_name',
            'price_list', 'price_list_code', 'customer', 'customer_name',
            'currency', 'currency_code', 'is_active', 'note',
            'created_at', 'updated_at',
        ]


class PosTerminalWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    name = serializers.CharField(max_length=100)
    warehouse_id = serializers.IntegerField()
    price_list_id = serializers.IntegerField(required=False, allow_null=True)
    customer_id = serializers.IntegerField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosShiftSerializer(serializers.ModelSerializer):
    terminal_name = serializers.CharField(source='terminal.name', read_only=True)
    opened_by_name = serializers.SerializerMethodField()
    closed_by_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = PosShift
        fields = [
            'id', 'code', 'terminal', 'terminal_name', 'status', 'status_display',
            'opened_by_name', 'opened_at', 'opening_cash',
            'closed_by_name', 'closed_at', 'expected_cash', 'counted_cash',
            'cash_difference', 'sales_count', 'sales_total', 'cash_total',
            'non_cash_total', 'note', 'created_at', 'updated_at',
        ]

    def get_opened_by_name(self, obj):
        return obj.opened_by.username if obj.opened_by else ''

    def get_closed_by_name(self, obj):
        return obj.closed_by.username if obj.closed_by else ''


class PosShiftOpenSerializer(serializers.Serializer):
    terminal_id = serializers.IntegerField()
    opening_cash = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosShiftCloseSerializer(serializers.Serializer):
    counted_cash = serializers.DecimalField(max_digits=14, decimal_places=2)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosOrderLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    effective_unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, read_only=True,
    )

    class Meta:
        model = PosOrderLine
        fields = [
            'id', 'line_no', 'sku', 'sku_code', 'product_title',
            'quantity', 'unit_price', 'discount_percent', 'tax_rate',
            'amount', 'tax_amount', 'effective_unit_price', 'description',
        ]


class PosPaymentSerializer(serializers.ModelSerializer):
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    finance_payment_doc_no = serializers.SerializerMethodField()

    class Meta:
        model = PosPayment
        fields = [
            'id', 'method', 'method_display', 'amount', 'tendered', 'change',
            'reference', 'finance_payment', 'finance_payment_doc_no', 'created_at',
        ]

    def get_finance_payment_doc_no(self, obj):
        return obj.finance_payment.doc_no if obj.finance_payment else ''


class PosOrderSerializer(serializers.ModelSerializer):
    shift_code = serializers.CharField(source='shift.code', read_only=True)
    terminal_name = serializers.CharField(source='terminal.name', read_only=True)
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    cashier_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    invoice_doc_no = serializers.SerializerMethodField()
    invoice_total = serializers.SerializerMethodField()
    inout_doc_no = serializers.SerializerMethodField()
    lines = PosOrderLineSerializer(many=True, read_only=True)
    payments = PosPaymentSerializer(many=True, read_only=True)

    class Meta:
        model = PosOrder
        fields = [
            'id', 'code', 'shift', 'shift_code', 'terminal', 'terminal_name',
            'customer', 'customer_name', 'doc_date', 'status', 'status_display',
            'currency', 'conversion_rate', 'subtotal', 'discount_amount',
            'tax_amount', 'total_amount', 'paid_amount', 'change_amount',
            'invoice', 'invoice_doc_no', 'invoice_total', 'inout', 'inout_doc_no',
            'cashier_name', 'note', 'created_at', 'updated_at', 'lines', 'payments',
        ]

    def get_cashier_name(self, obj):
        return obj.cashier.username if obj.cashier else ''

    def get_invoice_doc_no(self, obj):
        return obj.invoice.doc_no if obj.invoice else ''

    def get_invoice_total(self, obj):
        return str(obj.invoice.total_amount) if obj.invoice else '0.00'

    def get_inout_doc_no(self, obj):
        return obj.inout.doc_no if obj.inout else ''


class PosOrderListSerializer(PosOrderSerializer):
    class Meta(PosOrderSerializer.Meta):
        fields = [f for f in PosOrderSerializer.Meta.fields if f not in ('lines', 'payments')]


class PosLineWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4)
    unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, allow_null=True,
    )
    discount_percent = serializers.DecimalField(
        max_digits=9, decimal_places=4, required=False, allow_null=True,
    )
    tax_rate = serializers.DecimalField(
        max_digits=6, decimal_places=4, required=False, allow_null=True,
    )
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosPaymentWriteSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PosPayment.Method.choices)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    tendered = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True,
    )
    reference = serializers.CharField(required=False, allow_blank=True, max_length=100)


class PosCheckoutSerializer(serializers.Serializer):
    terminal_id = serializers.IntegerField()
    shift_id = serializers.IntegerField(required=False, allow_null=True)
    customer_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False)
    conversion_rate = serializers.DecimalField(
        max_digits=18, decimal_places=8, required=False, default=1,
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = PosLineWriteSerializer(many=True)
    payments = PosPaymentWriteSerializer(many=True)
