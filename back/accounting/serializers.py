"""财务会计序列化：主数据（spec §5.2）与凭证/总账（spec §5.3）。"""
from decimal import Decimal

from rest_framework import serializers

from common_doc.doc_status import DocStatus
from common_doc.models import Currency
from core.services import next_number
from partners.models import BusinessPartner

from .models import (
    Account,
    AcctSchema,
    Budget,
    BudgetAlert,
    BudgetLine,
    Distribution,
    DistributionLine,
    FactLine,
    Invoice,
    InvoiceLine,
    InvoicePaySchedule,
    Journal,
    JournalBatch,
    JournalLine,
    Period,
    PeriodControl,
    SchemaDefaultAccount,
)
from .services import AccountingError, default_schema


class AccountSerializer(serializers.ModelSerializer):
    account_type_display = serializers.CharField(source='get_account_type_display', read_only=True)
    direction_display = serializers.CharField(source='get_direction_display', read_only=True)
    standard_display = serializers.CharField(source='get_standard_display', read_only=True)
    parent_name = serializers.CharField(source='parent.name', read_only=True, default='')
    has_children = serializers.SerializerMethodField()

    class Meta:
        model = Account
        fields = [
            'id', 'standard', 'standard_display',
            'code', 'name', 'account_type', 'account_type_display',
            'direction', 'direction_display', 'parent', 'parent_name',
            'is_summary', 'is_active', 'description', 'has_children',
        ]
        extra_kwargs = {'direction': {'required': False}, 'standard': {'required': False}}

    def get_has_children(self, obj):
        return obj.children.exists()

    def validate(self, attrs):
        parent = attrs.get('parent', getattr(self.instance, 'parent', None))
        account_type = attrs.get('account_type', getattr(self.instance, 'account_type', None))
        standard = attrs.get('standard', getattr(self.instance, 'standard', Account.Standard.CAS2024))
        if parent is not None and account_type and parent.account_type != account_type:
            raise serializers.ValidationError({'parent': '上级科目的类别必须一致'})
        if parent is not None and parent.standard != standard:
            raise serializers.ValidationError({'parent': '上级科目必须属于同一准则'})
        code = attrs.get('code', getattr(self.instance, 'code', None))
        if code:
            qs = Account.objects.filter(standard=standard, code=code.strip())
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'code': f'该准则下科目编码 {code} 已存在'},
                )
        return attrs


class AcctSchemaSerializer(serializers.ModelSerializer):
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    currency_name = serializers.CharField(source='currency.name', read_only=True)
    standard_display = serializers.CharField(source='get_standard_display', read_only=True)
    purpose_display = serializers.CharField(source='get_purpose_display', read_only=True)
    costing_method_display = serializers.CharField(source='get_costing_method_display', read_only=True)
    default_count = serializers.SerializerMethodField()

    class Meta:
        model = AcctSchema
        fields = [
            'id', 'name', 'standard', 'standard_display', 'purpose', 'purpose_display',
            'currency', 'currency_code', 'currency_name',
            'costing_method', 'costing_method_display', 'is_default', 'is_active',
            'default_count',
        ]

    def get_default_count(self, obj):
        return obj.default_accounts.count()


class SchemaDefaultAccountSerializer(serializers.ModelSerializer):
    key_display = serializers.CharField(source='get_key_display', read_only=True)
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)

    class Meta:
        model = SchemaDefaultAccount
        fields = ['id', 'key', 'key_display', 'account', 'account_code', 'account_name']


class PeriodControlSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = PeriodControl
        fields = ['id', 'doc_type', 'status', 'status_display']


class PeriodSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    label = serializers.SerializerMethodField()
    controls = PeriodControlSerializer(many=True, read_only=True)

    class Meta:
        model = Period
        fields = [
            'id', 'year', 'period_no', 'label', 'start_date', 'end_date',
            'status', 'status_display', 'controls',
        ]

    def get_label(self, obj):
        return str(obj)


class JournalBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = JournalBatch
        fields = ['id', 'doc_no', 'doc_date', 'description', 'created_at']
        read_only_fields = ['doc_no', 'created_at']


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')

    class Meta:
        model = JournalLine
        fields = [
            'id', 'line_no', 'account', 'account_code', 'account_name',
            'description', 'debit', 'credit', 'partner', 'partner_name',
            'product', 'product_name', 'org',
        ]
        read_only_fields = ['id', 'line_no']


class JournalSerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True)
    schema = serializers.PrimaryKeyRelatedField(queryset=AcctSchema.objects.all(), required=False)
    currency = serializers.PrimaryKeyRelatedField(queryset=Currency.objects.all(), required=False)
    schema_name = serializers.CharField(source='schema.name', read_only=True)
    schema_purpose = serializers.CharField(source='schema.purpose', read_only=True)
    schema_standard = serializers.CharField(source='schema.standard', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    batch_no = serializers.CharField(source='batch.doc_no', read_only=True, default='')
    copied_from_no = serializers.CharField(source='copied_from.doc_no', read_only=True, default='')
    period_label = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default='')
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    total_debit = serializers.SerializerMethodField()
    total_credit = serializers.SerializerMethodField()

    class Meta:
        model = Journal
        fields = [
            'id', 'doc_no', 'doc_date', 'batch', 'batch_no', 'period', 'period_label',
            'schema', 'schema_name', 'schema_purpose', 'schema_standard',
            'currency', 'currency_code', 'conversion_rate',
            'description', 'doc_status', 'doc_status_display', 'posted', 'posted_display',
            'posting_note', 'created_by', 'created_by_name', 'org', 'created_at', 'updated_at',
            'copied_from', 'copied_from_no', 'total_debit', 'total_credit', 'lines',
        ]
        read_only_fields = [
            'id', 'doc_no', 'period', 'doc_status', 'posted', 'posting_note',
            'created_by', 'created_at', 'updated_at', 'copied_from',
        ]

    def get_period_label(self, obj):
        return str(obj.period) if obj.period_id else ''

    def get_total_debit(self, obj):
        return str(obj.total_debit)

    def get_total_credit(self, obj):
        return str(obj.total_credit)

    def validate(self, attrs):
        instance = self.instance
        schema = attrs.get('schema') or (instance.schema if instance else None)
        if schema is None:
            try:
                schema = default_schema()
            except AccountingError as exc:
                raise serializers.ValidationError({'schema': str(exc)})
            attrs['schema'] = schema
        if not schema.is_active:
            raise serializers.ValidationError({'schema': '账套已停用，不能录入凭证'})

        currency = attrs.get('currency') or (instance.currency if instance else schema.currency)
        if currency is None:
            raise serializers.ValidationError({'currency': '请选择源币种'})
        attrs['currency'] = currency
        rate = attrs.get('conversion_rate')
        if rate is None:
            rate = instance.conversion_rate if instance else Decimal('1')
        if currency.id == schema.currency_id:
            attrs['conversion_rate'] = Decimal('1')
        elif rate is None or rate <= 0:
            raise serializers.ValidationError({'conversion_rate': '外币凭证必须填写大于 0 的折算汇率'})

        if instance is not None and instance.doc_status != DocStatus.DRAFTED:
            raise serializers.ValidationError({'doc_status': '只有草稿凭证可以编辑'})
        if instance is None and not attrs.get('lines'):
            raise serializers.ValidationError({'lines': '凭证至少需要一行分录'})
        return attrs

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        journal = Journal.objects.create(doc_no=next_number('journal'), **validated_data)
        self._replace_lines(journal, lines_data)
        return journal

    def update(self, instance, validated_data):
        lines_data = validated_data.pop('lines', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
        return instance

    def _replace_lines(self, journal, lines_data):
        JournalLine.objects.bulk_create([
            JournalLine(
                journal=journal,
                line_no=index + 1,
                account=row['account'],
                description=row.get('description', ''),
                debit=row.get('debit') or Decimal('0'),
                credit=row.get('credit') or Decimal('0'),
                partner=row.get('partner'),
                product=row.get('product'),
                org=row.get('org') or journal.org,
            )
            for index, row in enumerate(lines_data)
        ])


class InvoiceLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True, default='')
    tax_name = serializers.CharField(source='tax.name', read_only=True, default='')
    purchase_order_item_label = serializers.SerializerMethodField()
    net_amount = serializers.SerializerMethodField()
    tax_amount = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceLine
        fields = [
            'id', 'line_no', 'product', 'product_name', 'sku', 'sku_code',
            'description', 'quantity', 'unit_price', 'tax_rate', 'tax', 'tax_name',
            'purchase_order_item', 'purchase_order_item_label', 'inout_line',
            'net_amount', 'tax_amount',
        ]
        read_only_fields = ['id', 'line_no', 'net_amount', 'tax_amount']

    def get_purchase_order_item_label(self, obj):
        item = obj.purchase_order_item
        if item is None:
            return ''
        return f'{item.order.code} / {item.sku.code}'

    def get_net_amount(self, obj):
        return str(obj.net_amount)

    def get_tax_amount(self, obj):
        return str(obj.tax_amount)


class InvoicePayScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoicePaySchedule
        fields = ['id', 'seq', 'due_date', 'amount', 'note']
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True)
    schema = serializers.PrimaryKeyRelatedField(queryset=AcctSchema.objects.all(), required=False)
    currency = serializers.PrimaryKeyRelatedField(queryset=Currency.objects.all(), required=False)
    partner = serializers.PrimaryKeyRelatedField(queryset=BusinessPartner.objects.all())
    schema_name = serializers.CharField(source='schema.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    direction_display = serializers.CharField(source='get_direction_display', read_only=True)
    period_label = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default='')
    doc_status_display = serializers.CharField(source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    net_amount = serializers.SerializerMethodField()
    tax_amount = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()
    payment_term_name = serializers.CharField(source='payment_term.name', read_only=True, default='')
    purchase_order_code = serializers.CharField(source='purchase_order.code', read_only=True, default='')
    sales_order_code = serializers.CharField(source='sales_order.code', read_only=True, default='')
    return_of_doc_no = serializers.CharField(source='return_of.doc_no', read_only=True, default='')
    is_matched = serializers.BooleanField(read_only=True)
    pay_schedules = InvoicePayScheduleSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'doc_no', 'direction', 'direction_display', 'doc_date', 'period',
            'period_label', 'schema', 'schema_name', 'currency', 'currency_code',
            'conversion_rate', 'partner', 'partner_name', 'description',
            'partner_ref', 'payment_term', 'payment_term_name', 'purchase_order',
            'purchase_order_code', 'sales_order', 'sales_order_code',
            'is_return', 'return_of', 'return_of_doc_no',
            'is_matched', 'pay_schedules',
            'doc_status', 'doc_status_display', 'posted', 'posted_display', 'posting_note',
            'created_by', 'created_by_name', 'org', 'created_at', 'updated_at',
            'net_amount', 'tax_amount', 'total_amount', 'lines',
        ]
        read_only_fields = [
            'id', 'doc_no', 'period', 'doc_status', 'posted', 'posting_note',
            'created_by', 'created_at', 'updated_at',
        ]

    def get_period_label(self, obj):
        return str(obj.period) if obj.period_id else ''

    def get_net_amount(self, obj):
        return str(obj.net_amount)

    def get_tax_amount(self, obj):
        return str(obj.tax_amount)

    def get_total_amount(self, obj):
        return str(obj.total_amount)

    def validate(self, attrs):
        instance = self.instance
        schema = attrs.get('schema') or (instance.schema if instance else None)
        if schema is None:
            try:
                schema = default_schema()
            except AccountingError as exc:
                raise serializers.ValidationError({'schema': str(exc)})
            attrs['schema'] = schema

        currency = attrs.get('currency') or (instance.currency if instance else schema.currency)
        if currency is None:
            raise serializers.ValidationError({'currency': '请选择源币种'})
        attrs['currency'] = currency
        rate = attrs.get('conversion_rate')
        if currency.id == schema.currency_id:
            attrs['conversion_rate'] = Decimal('1')
        else:
            if rate is None:
                rate = instance.conversion_rate if instance else None
            if rate is None or rate <= 0:
                raise serializers.ValidationError({'conversion_rate': '外币发票必须填写大于 0 的折算汇率'})
            attrs['conversion_rate'] = rate

        if instance is not None:
            if instance.doc_status != DocStatus.DRAFTED:
                raise serializers.ValidationError({'doc_status': '只有草稿发票可以编辑'})
            if attrs.get('direction') and attrs['direction'] != instance.direction:
                raise serializers.ValidationError({'direction': '发票方向不允许修改'})
        elif not attrs.get('direction'):
            raise serializers.ValidationError({'direction': '请选择发票方向'})
        if instance is None and not attrs.get('lines'):
            raise serializers.ValidationError({'lines': '发票至少需要一行明细'})

        is_return = attrs.get('is_return', getattr(instance, 'is_return', False))
        return_of = attrs.get('return_of', getattr(instance, 'return_of', None))
        if is_return and return_of is None:
            raise serializers.ValidationError({'return_of': '红字发票必须指定原发票'})
        if is_return and return_of is not None and return_of.is_return:
            raise serializers.ValidationError({'return_of': '不能基于红字发票再开红字发票'})
        purchase_order = attrs.get('purchase_order', getattr(instance, 'purchase_order', None))
        partner = attrs.get('partner', getattr(instance, 'partner', None))
        if purchase_order is not None and partner is not None and purchase_order.partner_id != partner.id:
            raise serializers.ValidationError({'partner': '发票供应商与采购单供应商不一致'})
        return attrs

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        biz_type = (
            'purchase_invoice' if validated_data['direction'] == Invoice.Direction.PURCHASE
            else 'sales_invoice'
        )
        invoice = Invoice.objects.create(doc_no=next_number(biz_type), **validated_data)
        self._replace_lines(invoice, lines_data)
        return invoice

    def update(self, instance, validated_data):
        lines_data = validated_data.pop('lines', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
        return instance

    def _replace_lines(self, invoice, lines_data):
        InvoiceLine.objects.bulk_create([
            InvoiceLine(
                invoice=invoice,
                line_no=index + 1,
                product=row['product'],
                sku=row.get('sku'),
                description=row.get('description', ''),
                quantity=row.get('quantity') or Decimal('1'),
                unit_price=row.get('unit_price') or Decimal('0'),
                tax_rate=row.get('tax_rate') or (row.get('tax').rate if row.get('tax') else Decimal('0')),
                tax=row.get('tax'),
                purchase_order_item=row.get('purchase_order_item'),
                inout_line=row.get('inout_line'),
            )
            for index, row in enumerate(lines_data)
        ])


class LedgerLineSerializer(serializers.ModelSerializer):
    date = serializers.DateField(source='fact.date_acct', read_only=True)
    doc_type = serializers.CharField(source='fact.doc_type', read_only=True)
    doc_id = serializers.IntegerField(source='fact.doc_id', read_only=True)
    doc_no = serializers.CharField(source='fact.doc_no', read_only=True)
    posting_type = serializers.CharField(source='fact.posting_type', read_only=True)
    kind = serializers.CharField(source='fact.kind', read_only=True)
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    debit = serializers.DecimalField(source='amount_acct_dr', max_digits=18, decimal_places=2, read_only=True)
    credit = serializers.DecimalField(source='amount_acct_cr', max_digits=18, decimal_places=2, read_only=True)
    source_debit = serializers.DecimalField(
        source='amount_source_dr', max_digits=18, decimal_places=2, read_only=True,
    )
    source_credit = serializers.DecimalField(
        source='amount_source_cr', max_digits=18, decimal_places=2, read_only=True,
    )

    class Meta:
        model = FactLine
        fields = [
            'id', 'fact_id', 'date', 'doc_type', 'doc_id', 'doc_no', 'posting_type', 'kind',
            'account_id', 'account_code', 'account_name', 'description', 'debit', 'credit',
            'source_debit', 'source_credit', 'partner_id', 'partner_name',
            'product_id', 'product_name', 'org_id', 'org_name', 'source_line_id',
        ]


class BudgetLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)

    class Meta:
        model = BudgetLine
        fields = ['id', 'account', 'account_code', 'account_name', 'period_no', 'amount', 'note']
        extra_kwargs = {'period_no': {'required': False}}

    def validate_period_no(self, value):
        if value is None:
            return 0
        if value < 0 or value > 12:
            raise serializers.ValidationError('期间号必须在 0–12 之间（0 表示全年）')
        return value

    def validate_amount(self, value):
        if value is None or value < 0:
            raise serializers.ValidationError('预算金额不能为负数')
        return value


class BudgetSerializer(serializers.ModelSerializer):
    lines = BudgetLineSerializer(many=True, required=False)
    control_mode_display = serializers.CharField(source='get_control_mode_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    schema_name = serializers.CharField(source='schema.name', read_only=True)

    class Meta:
        model = Budget
        fields = [
            'id', 'code', 'name', 'schema', 'schema_name', 'org', 'org_name', 'year',
            'control_mode', 'control_mode_display', 'status', 'status_display',
            'note', 'lines',
        ]
        extra_kwargs = {
            'schema': {'required': False},
            'year': {'required': False},
        }

    def validate(self, attrs):
        schema = attrs.get('schema', getattr(self.instance, 'schema', None))
        if schema is None:
            attrs['schema'] = default_schema()
        year = attrs.get('year', getattr(self.instance, 'year', None))
        if year is None:
            raise serializers.ValidationError({'year': '预算年度不能为空'})
        lines = attrs.get('lines')
        if lines is not None:
            keys = [(row['account'].pk, row.get('period_no') or 0) for row in lines]
            if len(keys) != len(set(keys)):
                raise serializers.ValidationError({'lines': '同一科目同一期间只能有一条预算'})
        return attrs

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        budget = Budget.objects.create(**validated_data)
        self._replace_lines(budget, lines_data)
        return budget

    def update(self, instance, validated_data):
        lines_data = validated_data.pop('lines', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
        return instance

    def _replace_lines(self, budget, lines_data):
        BudgetLine.objects.bulk_create([
            BudgetLine(
                budget=budget,
                account=row['account'],
                period_no=row.get('period_no') or 0,
                amount=row.get('amount') or Decimal('0'),
                note=row.get('note', ''),
            )
            for row in lines_data
        ])


class BudgetAlertSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    budget_code = serializers.CharField(source='budget.code', read_only=True)

    class Meta:
        model = BudgetAlert
        fields = [
            'id', 'budget_id', 'budget_code', 'account_id', 'account_code', 'account_name',
            'year', 'period_no', 'budget_amount', 'actual_amount', 'committed_amount',
            'document_amount', 'over_amount', 'control_mode', 'doc_type', 'doc_id',
            'doc_no', 'message', 'created_at',
        ]


class DistributionLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source='account.code', read_only=True)
    account_name = serializers.CharField(source='account.name', read_only=True)
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')

    class Meta:
        model = DistributionLine
        fields = [
            'id', 'line_no', 'account', 'account_code', 'account_name',
            'org', 'org_name', 'product', 'product_name',
            'percentage', 'amount', 'note',
        ]
        extra_kwargs = {'line_no': {'required': False}, 'amount': {'required': False}}

    def validate_percentage(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError('分摊比例必须大于 0')
        return value


class DistributionSerializer(serializers.ModelSerializer):
    lines = DistributionLineSerializer(many=True, required=False)
    source_account_code = serializers.CharField(source='source_account.code', read_only=True)
    source_account_name = serializers.CharField(source='source_account.name', read_only=True)
    org_name = serializers.CharField(source='org.name', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    journal_no = serializers.CharField(source='journal.doc_no', read_only=True, default='')

    class Meta:
        model = Distribution
        fields = [
            'id', 'code', 'name', 'schema', 'doc_date', 'period', 'source_account',
            'source_account_code', 'source_account_name', 'total_amount',
            'org', 'org_name', 'status', 'status_display', 'journal', 'journal_no',
            'description', 'lines', 'executed_at',
        ]
        extra_kwargs = {
            'schema': {'required': False},
            'status': {'read_only': True},
            'period': {'read_only': True},
            'journal': {'read_only': True},
            'executed_at': {'read_only': True},
        }

    def validate(self, attrs):
        if attrs.get('schema') is None and getattr(self.instance, 'schema', None) is None:
            attrs['schema'] = default_schema()
        total = attrs.get('total_amount', getattr(self.instance, 'total_amount', None))
        if total is not None and total <= 0:
            raise serializers.ValidationError({'total_amount': '分摊总额必须大于 0'})
        lines = attrs.get('lines')
        if lines is not None:
            if not lines:
                raise serializers.ValidationError({'lines': '分摊至少需要一行明细'})
            percentage_total = sum((row.get('percentage') or Decimal('0')) for row in lines)
            if abs(percentage_total - Decimal('100')) > Decimal('0.01'):
                raise serializers.ValidationError(
                    {'lines': f'分摊比例合计必须为 100%，当前 {percentage_total}%'},
                )
        return attrs

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        distribution = Distribution.objects.create(**validated_data)
        self._replace_lines(distribution, lines_data)
        return distribution

    def update(self, instance, validated_data):
        lines_data = validated_data.pop('lines', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
        return instance

    def _replace_lines(self, distribution, lines_data):
        DistributionLine.objects.bulk_create([
            DistributionLine(
                distribution=distribution,
                line_no=row.get('line_no') or index + 1,
                account=row['account'],
                org=row.get('org'),
                product=row.get('product'),
                percentage=row.get('percentage') or Decimal('0'),
                amount=row.get('amount') or Decimal('0'),
                note=row.get('note', ''),
            )
            for index, row in enumerate(lines_data)
        ])
