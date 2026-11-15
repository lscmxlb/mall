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
    FactLine,
    Invoice,
    InvoiceLine,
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
    parent_name = serializers.CharField(source='parent.name', read_only=True, default='')
    has_children = serializers.SerializerMethodField()

    class Meta:
        model = Account
        fields = [
            'id', 'code', 'name', 'account_type', 'account_type_display',
            'direction', 'direction_display', 'parent', 'parent_name',
            'is_summary', 'is_active', 'description', 'has_children',
        ]
        extra_kwargs = {'direction': {'required': False}}

    def get_has_children(self, obj):
        return obj.children.exists()

    def validate(self, attrs):
        parent = attrs.get('parent', getattr(self.instance, 'parent', None))
        account_type = attrs.get('account_type', getattr(self.instance, 'account_type', None))
        if parent is not None and account_type and parent.account_type != account_type:
            raise serializers.ValidationError({'parent': '上级科目的类别必须一致'})
        return attrs


class AcctSchemaSerializer(serializers.ModelSerializer):
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    currency_name = serializers.CharField(source='currency.name', read_only=True)
    costing_method_display = serializers.CharField(source='get_costing_method_display', read_only=True)
    default_count = serializers.SerializerMethodField()

    class Meta:
        model = AcctSchema
        fields = [
            'id', 'name', 'standard', 'currency', 'currency_code', 'currency_name',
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
    product_name = serializers.CharField(source='product.name', read_only=True, default='')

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
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    batch_no = serializers.CharField(source='batch.doc_no', read_only=True, default='')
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
            'schema', 'schema_name', 'currency', 'currency_code', 'conversion_rate',
            'description', 'doc_status', 'doc_status_display', 'posted', 'posted_display',
            'posting_note', 'created_by', 'created_by_name', 'org', 'created_at', 'updated_at',
            'total_debit', 'total_credit', 'lines',
        ]
        read_only_fields = [
            'id', 'doc_no', 'period', 'doc_status', 'posted', 'posting_note',
            'created_by', 'created_at', 'updated_at',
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
    net_amount = serializers.SerializerMethodField()
    tax_amount = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceLine
        fields = [
            'id', 'line_no', 'product', 'product_name', 'sku', 'sku_code',
            'description', 'quantity', 'unit_price', 'tax_rate',
            'net_amount', 'tax_amount',
        ]
        read_only_fields = ['id', 'line_no', 'net_amount', 'tax_amount']

    def get_net_amount(self, obj):
        return str(obj.net_amount)

    def get_tax_amount(self, obj):
        return str(obj.tax_amount)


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

    class Meta:
        model = Invoice
        fields = [
            'id', 'doc_no', 'direction', 'direction_display', 'doc_date', 'period',
            'period_label', 'schema', 'schema_name', 'currency', 'currency_code',
            'conversion_rate', 'partner', 'partner_name', 'description',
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
                tax_rate=row.get('tax_rate') or Decimal('0'),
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
    product_name = serializers.CharField(source='product.name', read_only=True, default='')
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
