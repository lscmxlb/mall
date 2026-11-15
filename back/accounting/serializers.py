"""财务会计主数据序列化（spec §5.2）。"""
from rest_framework import serializers

from .models import Account, AcctSchema, Period, PeriodControl, SchemaDefaultAccount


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
