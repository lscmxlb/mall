from decimal import Decimal

from rest_framework import serializers

from .models import DiscountBreak, DiscountSchema, PriceList, PriceListVersion, ProductPrice


class PriceListSerializer(serializers.ModelSerializer):
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    discount_schema_name = serializers.CharField(
        source='discount_schema.name', read_only=True, default='',
    )

    class Meta:
        model = PriceList
        fields = [
            'id', 'code', 'name', 'list_type', 'currency', 'currency_code',
            'discount_schema', 'discount_schema_name', 'description', 'priority',
            'is_active', 'org', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def validate_code(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('价目表编码不能为空')
        return value


class PriceListVersionSerializer(serializers.ModelSerializer):
    price_list_code = serializers.CharField(source='price_list.code', read_only=True)
    pricing_mode_display = serializers.CharField(source='get_pricing_mode_display', read_only=True)

    class Meta:
        model = PriceListVersion
        fields = [
            'id', 'price_list', 'price_list_code', 'version_no', 'valid_from', 'valid_to',
            'pricing_mode', 'pricing_mode_display', 'formula_params', 'note', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['price_list', 'created_at', 'updated_at']

    def validate(self, attrs):
        valid_from = attrs.get('valid_from') or getattr(self.instance, 'valid_from', None)
        valid_to = attrs.get('valid_to', getattr(self.instance, 'valid_to', None))
        if valid_from and valid_to and valid_to < valid_from:
            raise serializers.ValidationError({'valid_to': '失效日期不能早于生效日期'})
        return attrs


class ProductPriceSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    discount_schema_name = serializers.CharField(
        source='discount_schema.name', read_only=True, default='',
    )

    class Meta:
        model = ProductPrice
        fields = [
            'id', 'version', 'sku', 'sku_code', 'sku_name', 'partner', 'partner_name',
            'uom', 'uom_symbol', 'min_qty', 'price', 'discount_schema',
            'discount_schema_name', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['version', 'created_at', 'updated_at']

    def validate(self, attrs):
        min_qty = attrs.get('min_qty', getattr(self.instance, 'min_qty', Decimal('0')))
        price = attrs.get('price', getattr(self.instance, 'price', Decimal('0')))
        if min_qty is not None and min_qty < 0:
            raise serializers.ValidationError({'min_qty': '起订数量不能为负数'})
        if price is not None and price < 0:
            raise serializers.ValidationError({'price': '单价不能为负数'})
        return attrs


class DiscountSchemaSerializer(serializers.ModelSerializer):
    break_count = serializers.IntegerField(source='breaks.count', read_only=True)

    class Meta:
        model = DiscountSchema
        fields = [
            'id', 'code', 'name', 'schema_type', 'description', 'is_active',
            'break_count', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DiscountBreakSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')

    class Meta:
        model = DiscountBreak
        fields = [
            'id', 'schema', 'seq', 'min_qty', 'max_qty', 'discount_percent',
            'category', 'category_name', 'partner', 'partner_name', 'created_at',
        ]
        read_only_fields = ['schema', 'created_at']

    def validate(self, attrs):
        min_qty = attrs.get('min_qty', getattr(self.instance, 'min_qty', Decimal('0')))
        max_qty = attrs.get('max_qty', getattr(self.instance, 'max_qty', None))
        percent = attrs.get(
            'discount_percent', getattr(self.instance, 'discount_percent', Decimal('0')),
        )
        if percent < 0 or percent > 100:
            raise serializers.ValidationError({'discount_percent': '折扣百分比必须在 0–100 之间'})
        if max_qty is not None and max_qty < min_qty:
            raise serializers.ValidationError({'max_qty': '结束数量不能小于起始数量'})
        return attrs
