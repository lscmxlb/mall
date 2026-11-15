from rest_framework import serializers

from .models import (
    AccountingProfile,
    Allocation,
    AllocationLine,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    PaymentAllocate,
    Receivable,
    TaxRate,
)


class AccountingProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingProfile
        fields = [
            'status', 'open_date', 'taxpayer_type', 'currency', 'costing_method',
            'opened_at', 'updated_at',
        ]
        read_only_fields = ['status', 'opened_at']


class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = ['id', 'code', 'name', 'rate', 'taxpayer_type', 'is_active', 'sort']


class OpeningInventoryItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningInventoryItem
        fields = ['id', 'warehouse', 'product', 'sku', 'quantity', 'unit_cost', 'created_at']


class OpeningReceivablePayableSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)

    class Meta:
        model = OpeningReceivablePayable
        fields = ['id', 'direction', 'partner', 'partner_name', 'amount', 'note', 'created_at']


class OpeningFundItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningFundItem
        fields = ['id', 'category', 'account_name', 'amount', 'note', 'created_at']


class PayablePaymentSerializer(serializers.ModelSerializer):
    """应付详情里的付款流水（底层是统一 Payment 的核销行）。"""

    method_display = serializers.CharField(source='payment.get_method_display', read_only=True)
    paid_at = serializers.DateField(source='payment.doc_date', read_only=True)
    operator_name = serializers.SerializerMethodField()
    note = serializers.CharField(source='payment.note', read_only=True)
    payment_doc_no = serializers.CharField(source='payment.doc_no', read_only=True)

    class Meta:
        model = PaymentAllocate
        fields = [
            'id', 'payment_id', 'payment_doc_no', 'amount', 'discount_amount',
            'method_display', 'paid_at', 'operator_name', 'note',
        ]

    def get_operator_name(self, obj):
        user = obj.payment.created_by
        return user.username if user else ''


class PayableSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    purchase_code = serializers.CharField(source='purchase_order.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Payable
        fields = [
            'id', 'code', 'partner', 'partner_name', 'purchase_order', 'purchase_code',
            'amount', 'paid_amount', 'outstanding', 'status', 'status_display',
            'due_date', 'note', 'created_at', 'updated_at',
        ]


class PayableDetailSerializer(PayableSerializer):
    payments = serializers.SerializerMethodField()

    class Meta(PayableSerializer.Meta):
        fields = PayableSerializer.Meta.fields + ['payments']

    def get_payments(self, obj):
        rows = obj.payment_allocations.filter(applied=True).select_related(
            'payment__created_by',
        ).order_by('id')
        return PayablePaymentSerializer(rows, many=True).data


class PayablePaySerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    method = serializers.ChoiceField(choices=Payment.Method.choices, required=False, default='bank')
    paid_at = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class ReceivableSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    invoice_no = serializers.CharField(source='sales_invoice.doc_no', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Receivable
        fields = [
            'id', 'code', 'partner', 'partner_name', 'sales_invoice', 'invoice_no',
            'amount', 'received_amount', 'outstanding', 'status', 'status_display',
            'currency', 'conversion_rate', 'due_date', 'note', 'created_at', 'updated_at',
        ]


class ReceivableDetailSerializer(ReceivableSerializer):
    receipts = serializers.SerializerMethodField()

    class Meta(ReceivableSerializer.Meta):
        fields = ReceivableSerializer.Meta.fields + ['receipts']

    def get_receipts(self, obj):
        rows = obj.payment_allocations.filter(applied=True).select_related(
            'payment__created_by',
        ).order_by('id')
        return PayablePaymentSerializer(rows, many=True).data


class PaymentAllocateSerializer(serializers.ModelSerializer):
    receivable_code = serializers.SerializerMethodField()
    payable_code = serializers.SerializerMethodField()
    payment_doc_no = serializers.CharField(source='payment.doc_no', read_only=True)

    class Meta:
        model = PaymentAllocate
        fields = [
            'id', 'payment', 'payment_doc_no', 'receivable', 'receivable_code',
            'payable', 'payable_code', 'amount', 'discount_amount', 'fx_amount', 'applied',
        ]

    def get_receivable_code(self, obj):
        return obj.receivable.code if obj.receivable_id else ''

    def get_payable_code(self, obj):
        return obj.payable.code if obj.payable_id else ''


class PaymentSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    direction_display = serializers.CharField(source='get_direction_display', read_only=True)
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    allocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    unallocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    allocations = PaymentAllocateSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'doc_no', 'direction', 'direction_display', 'doc_date', 'period',
            'currency', 'conversion_rate', 'partner', 'partner_name', 'amount', 'method',
            'method_display', 'reference', 'note', 'applied', 'allocated_amount',
            'unallocated_amount', 'doc_status', 'status_display', 'posted', 'posting_note',
            'allocations', 'created_at', 'updated_at',
        ]


class PaymentCreateSerializer(serializers.Serializer):
    direction = serializers.ChoiceField(choices=Payment.Direction.choices)
    partner = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    method = serializers.ChoiceField(choices=Payment.Method.choices, required=False, default='bank')
    doc_date = serializers.DateField(required=False)
    currency = serializers.IntegerField(required=False, allow_null=True)
    conversion_rate = serializers.DecimalField(
        max_digits=18, decimal_places=8, required=False, allow_null=True,
    )
    reference = serializers.CharField(required=False, allow_blank=True, max_length=100)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    allocations = serializers.ListField(child=serializers.DictField(), required=False)


class PaymentAllocateRequestSerializer(serializers.Serializer):
    allocations = serializers.ListField(child=serializers.DictField(), allow_empty=False)


class AllocationLineSerializer(serializers.ModelSerializer):
    receivable_code = serializers.SerializerMethodField()
    payable_code = serializers.SerializerMethodField()

    class Meta:
        model = AllocationLine
        fields = ['id', 'receivable', 'receivable_code', 'payable', 'payable_code', 'amount']

    def get_receivable_code(self, obj):
        return obj.receivable.code if obj.receivable_id else ''

    def get_payable_code(self, obj):
        return obj.payable.code if obj.payable_id else ''


class AllocationSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    lines = AllocationLineSerializer(many=True, read_only=True)

    class Meta:
        model = Allocation
        fields = [
            'id', 'doc_no', 'doc_date', 'period', 'currency', 'partner', 'partner_name',
            'note', 'applied', 'doc_status', 'status_display', 'posted', 'posting_note',
            'lines', 'created_at', 'updated_at',
        ]


class AllocationCreateSerializer(serializers.Serializer):
    partner = serializers.IntegerField()
    lines = serializers.ListField(child=serializers.DictField(), allow_empty=False)
    doc_date = serializers.DateField(required=False)
    currency = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
