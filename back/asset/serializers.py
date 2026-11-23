"""资产域序列化（M4-3）。"""
from rest_framework import serializers

from .models import (
    Asset,
    AssetDelivery,
    AssetGroup,
    AssetRegistration,
    AssetRetirement,
    DepreciationLine,
    DepreciationRun,
)


class AssetGroupSerializer(serializers.ModelSerializer):
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    asset_count = serializers.SerializerMethodField()

    class Meta:
        model = AssetGroup
        fields = [
            'id', 'code', 'name', 'method', 'method_display', 'useful_life_months',
            'salvage_rate', 'note', 'is_active', 'asset_count', 'created_at', 'updated_at',
        ]

    def get_asset_count(self, obj):
        return obj.assets.count()


class AssetGroupWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    method = serializers.ChoiceField(choices=AssetGroup.Method.choices, required=False)
    useful_life_months = serializers.IntegerField(required=False, min_value=1)
    salvage_rate = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False, min_value=0, max_value=1)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    is_active = serializers.BooleanField(required=False)


class AssetSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source='group.name', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    product_title = serializers.CharField(
        source='product.title', read_only=True, default='')
    monthly_depreciation = serializers.SerializerMethodField()
    net_book_value = serializers.SerializerMethodField()
    remaining_depreciable = serializers.SerializerMethodField()
    open_delivery = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            'id', 'code', 'name', 'group', 'group_name', 'product', 'product_title',
            'status', 'status_display', 'method', 'method_display', 'acquisition_date',
            'in_service_date', 'retired_date', 'cost', 'salvage_value',
            'useful_life_months', 'total_units', 'units_used',
            'accumulated_depreciation', 'depreciated_months', 'last_depreciation_period', 'note',
            'monthly_depreciation', 'net_book_value', 'remaining_depreciable',
            'open_delivery', 'created_at', 'updated_at',
        ]

    def get_monthly_depreciation(self, obj):
        return str(obj.monthly_depreciation)

    def get_net_book_value(self, obj):
        return str(obj.net_book_value)

    def get_remaining_depreciable(self, obj):
        return str(obj.remaining_depreciable())

    def get_open_delivery(self, obj):
        row = obj.deliveries.filter(status=AssetDelivery.Status.DELIVERED).first()
        return row.id if row else None


class AssetListSerializer(AssetSerializer):
    pass


class AssetWriteSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=150)
    group_id = serializers.IntegerField(required=False, allow_null=True)
    product_id = serializers.IntegerField(required=False, allow_null=True)
    method = serializers.ChoiceField(choices=AssetGroup.Method.choices, required=False)
    acquisition_date = serializers.DateField(required=False, allow_null=True)
    in_service_date = serializers.DateField(required=False, allow_null=True)
    cost = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0)
    salvage_value = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0)
    useful_life_months = serializers.IntegerField(required=False, min_value=1)
    total_units = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, min_value=0)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
    activate = serializers.BooleanField(required=False, default=False)


class AssetDeliverySerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source='asset.code', read_only=True)
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    employee_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = AssetDelivery
        fields = [
            'id', 'code', 'asset', 'asset_code', 'asset_name', 'employee',
            'employee_name', 'department', 'delivery_date', 'expected_return_date',
            'returned_at', 'status', 'status_display', 'note', 'created_at',
        ]

    def get_employee_name(self, obj):
        return obj.employee.get_full_name() or obj.employee.username


class AssetDeliveryWriteSerializer(serializers.Serializer):
    asset_id = serializers.IntegerField(required=False)
    employee_id = serializers.IntegerField(required=False)
    department_id = serializers.IntegerField(required=False, allow_null=True)
    delivery_date = serializers.DateField(required=False)
    expected_return_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AssetRegistrationSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source='asset.code', read_only=True)

    class Meta:
        model = AssetRegistration
        fields = [
            'id', 'asset', 'asset_code', 'registration_no', 'registration_date',
            'expiry_date', 'provider', 'note', 'created_at',
        ]


class AssetRegistrationWriteSerializer(serializers.Serializer):
    registration_no = serializers.CharField(max_length=80)
    registration_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    provider = serializers.CharField(required=False, allow_blank=True, max_length=100)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class DepreciationLineSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source='asset.code', read_only=True)
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    method_display = serializers.CharField(source='get_method_display', read_only=True)

    class Meta:
        model = DepreciationLine
        fields = [
            'id', 'asset', 'asset_code', 'asset_name', 'method', 'method_display',
            'units', 'amount', 'accumulated_before', 'accumulated_after',
        ]


class DepreciationRunSerializer(serializers.ModelSerializer):
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True)
    lines = DepreciationLineSerializer(many=True, read_only=True)

    class Meta:
        model = DepreciationRun
        fields = [
            'id', 'code', 'period', 'doc_date', 'total_amount', 'line_count',
            'doc_status', 'doc_status_display', 'posted', 'posting_note',
            'created_at', 'updated_at', 'lines',
        ]


class DepreciationRunListSerializer(DepreciationRunSerializer):
    class Meta(DepreciationRunSerializer.Meta):
        fields = [f for f in DepreciationRunSerializer.Meta.fields if f != 'lines']


class DepreciationRunWriteSerializer(serializers.Serializer):
    period = serializers.CharField(max_length=6)
    doc_date = serializers.DateField(required=False)
    units_by_asset = serializers.DictField(required=False)


class AssetRetirementSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source='asset.code', read_only=True)
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True)
    gain_loss_type = serializers.SerializerMethodField()

    class Meta:
        model = AssetRetirement
        fields = [
            'id', 'code', 'asset', 'asset_code', 'asset_name', 'doc_date', 'proceeds',
            'cost_snapshot', 'accumulated_snapshot', 'gain_loss', 'gain_loss_type',
            'reason', 'doc_status', 'doc_status_display', 'posted', 'posting_note',
            'created_at', 'updated_at',
        ]

    def get_gain_loss_type(self, obj):
        if obj.gain_loss > 0:
            return 'gain'
        if obj.gain_loss < 0:
            return 'loss'
        return 'even'


class AssetRetirementWriteSerializer(serializers.Serializer):
    asset_id = serializers.IntegerField(required=False)
    proceeds = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0)
    doc_date = serializers.DateField(required=False)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)
