from decimal import Decimal

from rest_framework import serializers

from .models import (
    AccountingProfile,
    Allocation,
    AllocationLine,
    Bank,
    BankAccount,
    BankStatement,
    BankStatementLine,
    Cash,
    CashBook,
    CashLine,
    Dunning,
    DunningRun,
    DunningRunLine,
    Fund,
    FundUsage,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    PaymentAllocate,
    PaymentTerm,
    Receivable,
    Tax,
    TaxCategory,
    TaxDeclaration,
    TaxDeclarationLine,
)


class AccountingProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingProfile
        fields = [
            'status', 'open_date', 'taxpayer_type', 'currency', 'costing_method',
            'opened_at', 'updated_at',
        ]
        read_only_fields = ['status', 'opened_at']


class TaxCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxCategory
        fields = ['id', 'code', 'name', 'description', 'is_active']


class TaxSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    rate_display = serializers.SerializerMethodField()

    class Meta:
        model = Tax
        fields = [
            'id', 'code', 'name', 'rate', 'rate_display', 'taxpayer_type', 'category',
            'category_name', 'tax_type', 'valid_from', 'valid_to', 'is_active', 'sort',
        ]

    def get_rate_display(self, obj):
        value = (Decimal(obj.rate) * 100).normalize()
        return f'{value:f}%'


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
    mall_order_number = serializers.CharField(
        source='mall_order.order_number', read_only=True, default='',
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Receivable
        fields = [
            'id', 'code', 'partner', 'partner_name', 'sales_invoice', 'invoice_no',
            'mall_order', 'mall_order_number',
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
    bank_account_name = serializers.CharField(source='bank_account.name', read_only=True, default='')
    fund_name = serializers.CharField(source='fund.name', read_only=True, default='')
    fund_code = serializers.CharField(source='fund.code', read_only=True, default='')
    allocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    unallocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    allocations = PaymentAllocateSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'doc_no', 'direction', 'direction_display', 'doc_date', 'period',
            'currency', 'conversion_rate', 'partner', 'partner_name', 'amount', 'method',
            'method_display', 'bank_account', 'bank_account_name', 'fund', 'fund_code',
            'fund_name', 'reference', 'note',
            'applied', 'allocated_amount', 'unallocated_amount', 'doc_status', 'status_display',
            'posted', 'posting_note', 'allocations', 'created_at', 'updated_at',
        ]


class PaymentCreateSerializer(serializers.Serializer):
    direction = serializers.ChoiceField(choices=Payment.Direction.choices)
    partner = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    method = serializers.ChoiceField(choices=Payment.Method.choices, required=False, default='bank')
    bank_account = serializers.IntegerField(required=False, allow_null=True)
    fund = serializers.IntegerField(required=False, allow_null=True)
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


class BankSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bank
        fields = ['id', 'code', 'name', 'note', 'is_active', 'created_at']


class BankAccountSerializer(serializers.ModelSerializer):
    bank_name = serializers.CharField(source='bank.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    gl_account_code = serializers.CharField(source='gl_account.code', read_only=True)
    gl_account_name = serializers.CharField(source='gl_account.name', read_only=True)
    book_balance = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    statement_count = serializers.SerializerMethodField()

    class Meta:
        model = BankAccount
        fields = [
            'id', 'code', 'name', 'bank', 'bank_name', 'account_no', 'currency',
            'currency_code', 'gl_account', 'gl_account_code', 'gl_account_name',
            'opening_balance', 'book_balance', 'org', 'note', 'is_active',
            'statement_count', 'created_at', 'updated_at',
        ]

    def get_statement_count(self, obj):
        return obj.statements.count()


class BankCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bank
        fields = ['code', 'name', 'note', 'is_active']


class BankAccountCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankAccount
        fields = [
            'code', 'name', 'bank', 'account_no', 'currency', 'gl_account',
            'opening_balance', 'org', 'note', 'is_active',
        ]


class BankStatementLineSerializer(serializers.ModelSerializer):
    payment_doc_no = serializers.CharField(source='payment.doc_no', read_only=True, default='')
    payment_amount = serializers.SerializerMethodField()
    partner_name = serializers.SerializerMethodField()
    direction = serializers.CharField(read_only=True)
    amount = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    status_display = serializers.CharField(source='get_match_status_display', read_only=True)

    class Meta:
        model = BankStatementLine
        fields = [
            'id', 'line_no', 'value_date', 'description', 'reference',
            'deposit_amount', 'withdrawal_amount', 'amount', 'direction',
            'match_status', 'status_display', 'payment', 'payment_doc_no', 'payment_amount',
            'partner_name', 'matched_at', 'note',
        ]

    def get_partner_name(self, obj):
        return obj.payment.partner.name if obj.payment_id and obj.payment else ''

    def get_payment_amount(self, obj):
        return str(obj.payment.amount) if obj.payment_id and obj.payment else None


class BankStatementSerializer(serializers.ModelSerializer):
    bank_account_name = serializers.CharField(source='bank_account.name', read_only=True)
    bank_account_no = serializers.CharField(source='bank_account.account_no', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    deposits_total = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    withdrawals_total = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    line_count = serializers.SerializerMethodField()
    unmatched_count = serializers.SerializerMethodField()
    reconciliation = serializers.SerializerMethodField()

    class Meta:
        model = BankStatement
        fields = [
            'id', 'statement_no', 'bank_account', 'bank_account_name', 'bank_account_no',
            'statement_date', 'begin_balance', 'end_balance', 'status', 'status_display',
            'deposits_total', 'withdrawals_total', 'line_count', 'unmatched_count',
            'reconciliation', 'note', 'imported_by', 'created_at', 'updated_at',
        ]

    def get_line_count(self, obj):
        return obj.lines.count()

    def get_unmatched_count(self, obj):
        return obj.lines.filter(match_status=BankStatementLine.MatchStatus.UNMATCHED).count()

    def get_reconciliation(self, obj):
        return obj.reconciliation()


class BankStatementDetailSerializer(BankStatementSerializer):
    lines = BankStatementLineSerializer(many=True, read_only=True)

    class Meta(BankStatementSerializer.Meta):
        fields = BankStatementSerializer.Meta.fields + ['lines']


class BankStatementImportSerializer(serializers.Serializer):
    bank_account = serializers.IntegerField()
    statement_no = serializers.CharField(
        max_length=50, required=False, allow_blank=True,
        help_text='留空自动取号',
    )
    statement_date = serializers.DateField()
    begin_balance = serializers.DecimalField(
        max_digits=16, decimal_places=2, required=False, default=0,
    )
    end_balance = serializers.DecimalField(
        max_digits=16, decimal_places=2, required=False, default=0,
    )
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    rows = serializers.ListField(child=serializers.DictField(), required=False)
    csv_text = serializers.CharField(required=False, allow_blank=True, style={'base_template': 'textarea.html'})
    ofx_text = serializers.CharField(required=False, allow_blank=True, style={'base_template': 'textarea.html'})


class BankStatementMatchSerializer(serializers.Serializer):
    payment = serializers.IntegerField()


class BankStatementAutoMatchSerializer(serializers.Serializer):
    window_days = serializers.IntegerField(required=False, min_value=0, max_value=90, default=7)


class CashBookSerializer(serializers.ModelSerializer):
    gl_account_code = serializers.CharField(source='gl_account.code', read_only=True)
    gl_account_name = serializers.CharField(source='gl_account.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    balance = serializers.SerializerMethodField()

    class Meta:
        model = CashBook
        fields = [
            'id', 'code', 'name', 'gl_account', 'gl_account_code', 'gl_account_name',
            'currency', 'currency_code', 'org', 'note', 'is_active', 'balance', 'created_at',
        ]

    def get_balance(self, obj):
        from django.db.models import Sum

        from common_doc.doc_status import DocStatus, Posted

        active = (DocStatus.COMPLETED, DocStatus.CLOSED)
        inflow = CashLine.objects.filter(
            cash__cash_book=obj, kind=CashLine.Kind.IN,
            cash__posted=Posted.POSTED, cash__doc_status__in=active,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        outflow = CashLine.objects.filter(
            cash__cash_book=obj, kind=CashLine.Kind.OUT,
            cash__posted=Posted.POSTED, cash__doc_status__in=active,
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        return inflow - outflow


class CashBookCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashBook
        fields = ['code', 'name', 'gl_account', 'currency', 'org', 'note', 'is_active']


class CashLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    kind_display = serializers.CharField(source='get_kind_display', read_only=True)

    class Meta:
        model = CashLine
        fields = [
            'id', 'line_no', 'kind', 'kind_display', 'account', 'account_code',
            'account_name', 'amount', 'description', 'partner', 'partner_name',
        ]


class CashSerializer(serializers.ModelSerializer):
    cash_book_name = serializers.CharField(source='cash_book.name', read_only=True)
    status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    inflow = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    outflow = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    lines = CashLineSerializer(many=True, read_only=True)

    class Meta:
        model = Cash
        fields = [
            'id', 'doc_no', 'doc_date', 'period', 'cash_book', 'cash_book_name',
            'description', 'inflow', 'outflow', 'doc_status', 'status_display', 'posted',
            'posting_note', 'lines', 'created_at', 'updated_at',
        ]


class CashCreateSerializer(serializers.Serializer):
    cash_book = serializers.IntegerField()
    doc_date = serializers.DateField(required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = serializers.ListField(child=serializers.DictField(), allow_empty=False)


class TaxDeclarationLineSerializer(serializers.ModelSerializer):
    tax_code = serializers.CharField(source='tax.code', read_only=True, default='')
    tax_name = serializers.CharField(source='tax.name', read_only=True, default='')

    class Meta:
        model = TaxDeclarationLine
        fields = [
            'id', 'tax', 'tax_code', 'tax_name', 'rate', 'base_amount', 'tax_amount',
        ]


class TaxDeclarationSerializer(serializers.ModelSerializer):
    period_label = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    type_display = serializers.CharField(source='get_declaration_type_display', read_only=True)
    lines = TaxDeclarationLineSerializer(many=True, read_only=True)

    class Meta:
        model = TaxDeclaration
        fields = [
            'id', 'period', 'period_label', 'declaration_type', 'type_display', 'status',
            'status_display', 'taxable_amount', 'tax_amount', 'note', 'filed_at',
            'created_by', 'lines', 'created_at', 'updated_at',
        ]

    def get_period_label(self, obj):
        return f'{obj.period.year}-{obj.period.period_no:02d}'


class DunningSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dunning
        fields = [
            'id', 'code', 'name', 'level', 'days_from', 'days_to',
            'fee_percent', 'interest_percent', 'is_active', 'note',
        ]

    def validate(self, attrs):
        from_days = attrs.get('days_from', getattr(self.instance, 'days_from', 1))
        to_days = attrs.get('days_to', getattr(self.instance, 'days_to', None))
        if to_days is not None and to_days < from_days:
            raise serializers.ValidationError({'days_to': '逾期止天数不能小于起天数'})
        return attrs


class DunningRunLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = DunningRunLine
        fields = [
            'id', 'receivable', 'partner_name', 'doc_no', 'due_date',
            'days_overdue', 'level', 'open_amount', 'fee', 'interest', 'letter_text',
        ]


class DunningRunSerializer(serializers.ModelSerializer):
    dunning_name = serializers.CharField(source='dunning.name', read_only=True, default='')
    created_by_name = serializers.CharField(
        source='created_by.username', read_only=True, default='',
    )

    class Meta:
        model = DunningRun
        fields = [
            'id', 'doc_no', 'run_date', 'as_of_date', 'dunning', 'dunning_name',
            'total_amount', 'total_fee', 'total_interest', 'line_count', 'note',
            'org', 'created_by', 'created_by_name', 'created_at',
        ]


class DunningRunDetailSerializer(DunningRunSerializer):
    lines = DunningRunLineSerializer(many=True, read_only=True)

    class Meta(DunningRunSerializer.Meta):
        fields = DunningRunSerializer.Meta.fields + ['lines']


class FundSerializer(serializers.ModelSerializer):
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    remaining = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    used_percent = serializers.SerializerMethodField()

    class Meta:
        model = Fund
        fields = [
            'id', 'code', 'name', 'purpose', 'total_amount', 'used_amount', 'remaining',
            'used_percent', 'currency', 'currency_code', 'org', 'org_name',
            'partner', 'partner_name', 'date_from', 'date_to', 'status',
            'status_display', 'note', 'created_at', 'updated_at',
        ]
        extra_kwargs = {'used_amount': {'read_only': True}, 'status': {'required': False}}

    def get_used_percent(self, obj):
        if not obj.total_amount:
            return '0.00'
        return f'{(obj.used_amount / obj.total_amount * 100):.2f}'

    def validate(self, attrs):
        total = attrs.get('total_amount', getattr(self.instance, 'total_amount', None))
        used = getattr(self.instance, 'used_amount', 0)
        if total is not None and total <= 0:
            raise serializers.ValidationError({'total_amount': '基金总额必须大于 0'})
        if total is not None and used and total < used:
            raise serializers.ValidationError({'total_amount': '基金总额不能小于已使用金额'})
        date_from = attrs.get('date_from', getattr(self.instance, 'date_from', None))
        date_to = attrs.get('date_to', getattr(self.instance, 'date_to', None))
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError({'date_to': '截止日期不能早于启用日期'})
        return attrs


class FundUsageSerializer(serializers.ModelSerializer):
    fund_code = serializers.CharField(source='fund.code', read_only=True)
    payment_no = serializers.CharField(source='payment.doc_no', read_only=True, default='')

    class Meta:
        model = FundUsage
        fields = [
            'id', 'fund', 'fund_code', 'payment', 'payment_no', 'doc_no',
            'amount', 'usage_date', 'note', 'created_at',
        ]


class PaymentTermSerializer(serializers.ModelSerializer):
    label = serializers.CharField(read_only=True)

    class Meta:
        model = PaymentTerm
        fields = [
            'id', 'code', 'name', 'net_days', 'discount_days', 'discount_percent',
            'description', 'is_active', 'label', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def validate(self, attrs):
        percent = attrs.get(
            'discount_percent', getattr(self.instance, 'discount_percent', Decimal('0')),
        )
        if percent < 0 or percent > 100:
            raise serializers.ValidationError({'discount_percent': '现金折扣百分比必须在 0–100 之间'})
        return attrs

