"""M3-6 销售员佣金序列化器。"""
from rest_framework import serializers

from .models import CommissionLine, CommissionRule, CommissionRun


class CommissionRuleSerializer(serializers.ModelSerializer):
    salesperson_name = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    basis_display = serializers.CharField(source='get_basis_display', read_only=True)

    class Meta:
        model = CommissionRule
        fields = [
            'id', 'name', 'salesperson', 'salesperson_name', 'category', 'category_name',
            'basis', 'basis_display', 'rate', 'priority', 'effective_from',
            'effective_to', 'is_active', 'note', 'created_at', 'updated_at',
        ]

    def get_salesperson_name(self, obj):
        if obj.salesperson is None:
            return ''
        return obj.salesperson.get_full_name() or obj.salesperson.username

    def get_category_name(self, obj):
        return obj.category.name if obj.category else ''


class CommissionRuleWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    salesperson_id = serializers.IntegerField(required=False, allow_null=True)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    basis = serializers.ChoiceField(
        choices=CommissionRule.Basis.choices, required=False,
        default=CommissionRule.Basis.COLLECTION,
    )
    rate = serializers.DecimalField(max_digits=7, decimal_places=4)
    priority = serializers.IntegerField(required=False, min_value=0, default=0)
    effective_from = serializers.DateField(required=False, allow_null=True)
    effective_to = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CommissionLineSerializer(serializers.ModelSerializer):
    invoice_no = serializers.CharField(source='invoice.doc_no', read_only=True, default='')
    invoice_line_no = serializers.IntegerField(
        source='invoice_line.line_no', read_only=True, default=0,
    )
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    rule_name = serializers.CharField(source='rule.name', read_only=True, default='')
    payment_no = serializers.CharField(
        source='payment_allocation.payment.doc_no', read_only=True, default='',
    )

    class Meta:
        model = CommissionLine
        fields = [
            'id', 'invoice', 'invoice_no', 'invoice_line', 'invoice_line_no',
            'payment_no', 'category', 'category_name', 'rule', 'rule_name',
            'base_amount', 'rate', 'amount', 'note', 'created_at',
        ]


class CommissionRunSerializer(serializers.ModelSerializer):
    salesperson_name = serializers.SerializerMethodField()
    basis_display = serializers.CharField(source='get_basis_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payable_code = serializers.CharField(source='payable.code', read_only=True, default='')
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default='')
    lines = CommissionLineSerializer(many=True, read_only=True)

    class Meta:
        model = CommissionRun
        fields = [
            'id', 'code', 'salesperson', 'salesperson_name', 'basis', 'basis_display',
            'period_start', 'period_end', 'status', 'status_display', 'total_base',
            'total_amount', 'line_count', 'payable', 'payable_code',
            'calculated_at', 'posted_at', 'cancelled_at', 'note',
            'created_by', 'created_by_name', 'created_at', 'updated_at', 'lines',
        ]

    def get_salesperson_name(self, obj):
        return obj.salesperson.get_full_name() or obj.salesperson.username


class CommissionRunListSerializer(serializers.ModelSerializer):
    salesperson_name = serializers.SerializerMethodField()
    basis_display = serializers.CharField(source='get_basis_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payable_code = serializers.CharField(source='payable.code', read_only=True, default='')

    class Meta:
        model = CommissionRun
        fields = [
            'id', 'code', 'salesperson', 'salesperson_name', 'basis', 'basis_display',
            'period_start', 'period_end', 'status', 'status_display',
            'total_base', 'total_amount', 'line_count', 'payable', 'payable_code',
            'calculated_at', 'posted_at', 'note', 'created_at',
        ]

    def get_salesperson_name(self, obj):
        return obj.salesperson.get_full_name() or obj.salesperson.username


class CommissionRunWriteSerializer(serializers.Serializer):
    salesperson_id = serializers.IntegerField()
    basis = serializers.ChoiceField(
        choices=CommissionRule.Basis.choices, required=False,
        default=CommissionRule.Basis.COLLECTION,
    )
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
