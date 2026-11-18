"""M3-5 POS 收银序列化器。"""
from rest_framework import serializers

from .models import (
    PosKey, PosKeyLayout, PosOrder, PosOrderLine, PosPayment, PosShift, PosTerminal,
)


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
    key_layout_name = serializers.SerializerMethodField()

    class Meta:
        model = PosTerminal
        fields = [
            'id', 'code', 'name', 'warehouse', 'warehouse_name',
            'price_list', 'price_list_code', 'customer', 'customer_name',
            'currency', 'currency_code', 'key_layout', 'key_layout_name',
            'is_active', 'note', 'created_at', 'updated_at',
        ]

    def get_key_layout_name(self, obj):
        return obj.key_layout.name if obj.key_layout else ''


class PosTerminalWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    name = serializers.CharField(max_length=100)
    warehouse_id = serializers.IntegerField()
    price_list_id = serializers.IntegerField(required=False, allow_null=True)
    customer_id = serializers.IntegerField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    key_layout_id = serializers.IntegerField(
        required=False, allow_null=True,
        help_text='留空使用全局默认布局；传 null 清空绑定',
    )
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosKeyWriteSerializer(serializers.Serializer):
    seq = serializers.IntegerField(required=False, min_value=1)
    name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    action = serializers.ChoiceField(choices=PosKey.Action.choices, required=False)
    sku_id = serializers.IntegerField(required=False, allow_null=True)
    payment_method = serializers.CharField(
        required=False, allow_blank=True, max_length=10,
    )
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    value = serializers.CharField(
        required=False, allow_blank=True, max_length=100,
        help_text='折扣键填折后百分比（90=九折）；数量键填加减步长',
    )
    target_layout_id = serializers.IntegerField(required=False, allow_null=True)
    span = serializers.IntegerField(required=False, min_value=1)
    shortcut = serializers.CharField(required=False, allow_blank=True, max_length=20)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PosKeyLayoutSerializer(serializers.ModelSerializer):
    keys = serializers.SerializerMethodField()
    terminal_count = serializers.SerializerMethodField()

    class Meta:
        model = PosKeyLayout
        fields = [
            'id', 'code', 'name', 'columns', 'is_default', 'is_active',
            'note', 'created_at', 'updated_at', 'keys', 'terminal_count',
        ]

    def get_keys(self, obj):
        from .pos_services import _key_payload

        # 布局编辑器需要看到停用的按键，收银台（terminal_key_layout）只下发启用的
        keys = obj.keys.select_related('sku__product', 'target_layout').order_by(
            'seq', 'id',
        )
        return [_key_payload(key) for key in keys]

    def get_terminal_count(self, obj):
        return obj.terminals.count()


class PosKeyLayoutWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    columns = serializers.IntegerField(required=False, min_value=1, max_value=12)
    is_default = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    keys = PosKeyWriteSerializer(many=True, required=False)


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
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    finance_payment_doc_no = serializers.SerializerMethodField()
    gateway_label = serializers.SerializerMethodField()

    class Meta:
        model = PosPayment
        fields = [
            'id', 'method', 'method_display', 'status', 'status_display',
            'gateway', 'gateway_label', 'out_trade_no', 'transaction_id',
            'pay_params', 'settled_at', 'amount', 'tendered', 'change',
            'reference', 'finance_payment', 'finance_payment_doc_no', 'created_at',
        ]

    def get_finance_payment_doc_no(self, obj):
        return obj.finance_payment.doc_no if obj.finance_payment else ''

    def get_gateway_label(self, obj):
        from .pos_gateway import PLUGIN_LABELS

        return PLUGIN_LABELS.get(obj.gateway, '')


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
    gateway = serializers.CharField(
        required=False, allow_blank=True, max_length=20,
        help_text='留空为线下即时收款；wechat_pay/yspay 走支付插件在线收款',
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
