"""UOM / 币种 / 汇率 REST 序列化（spec §4.5/§4.6）。"""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import ConversionRate, Currency, UOM, UOMConversion


class CleanModelSerializer(serializers.ModelSerializer):
    """把模型 clean() 的校验错误转成 DRF 400。"""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = self.instance or self.Meta.model()
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                getattr(exc, 'message_dict', None) or {'error': exc.messages}
            )
        return attrs


class UOMSerializer(CleanModelSerializer):
    class Meta:
        model = UOM
        fields = ['id', 'name', 'symbol', 'precision', 'is_base', 'is_active',
                  'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

    def validate_symbol(self, value):
        value = (value or '').strip()
        qs = UOM.objects.filter(symbol=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('符号已存在')
        return value


class UOMConversionSerializer(CleanModelSerializer):
    from_uom_symbol = serializers.CharField(source='from_uom.symbol', read_only=True)
    to_uom_symbol = serializers.CharField(source='to_uom.symbol', read_only=True)
    from_uom_name = serializers.CharField(source='from_uom.name', read_only=True)
    to_uom_name = serializers.CharField(source='to_uom.name', read_only=True)

    class Meta:
        model = UOMConversion
        fields = ['id', 'from_uom', 'from_uom_symbol', 'from_uom_name',
                  'to_uom', 'to_uom_symbol', 'to_uom_name', 'multiply', 'divide']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        from_uom = attrs.get('from_uom', getattr(self.instance, 'from_uom', None))
        to_uom = attrs.get('to_uom', getattr(self.instance, 'to_uom', None))
        qs = UOMConversion.objects.filter(from_uom=from_uom, to_uom=to_uom)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({'error': '该单位换算已存在'})
        return attrs


class CurrencySerializer(CleanModelSerializer):
    class Meta:
        model = Currency
        fields = ['id', 'code', 'name', 'symbol', 'precision', 'is_base', 'is_active',
                  'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']

    def validate_code(self, value):
        value = (value or '').strip().upper()
        qs = Currency.objects.filter(code=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('币种代码已存在')
        return value


class ConversionRateSerializer(CleanModelSerializer):
    from_currency_code = serializers.CharField(source='from_currency.code', read_only=True)
    to_currency_code = serializers.CharField(source='to_currency.code', read_only=True)
    rate_type_display = serializers.CharField(source='get_rate_type_display', read_only=True)

    class Meta:
        model = ConversionRate
        fields = ['id', 'from_currency', 'from_currency_code', 'to_currency', 'to_currency_code',
                  'rate_date', 'rate_type', 'rate_type_display', 'multiply', 'divide', 'created_at']
        read_only_fields = ['created_at']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        from_currency = attrs.get('from_currency', getattr(self.instance, 'from_currency', None))
        to_currency = attrs.get('to_currency', getattr(self.instance, 'to_currency', None))
        rate_date = attrs.get('rate_date', getattr(self.instance, 'rate_date', None))
        rate_type = attrs.get('rate_type', getattr(self.instance, 'rate_type', None))
        qs = ConversionRate.objects.filter(
            from_currency=from_currency, to_currency=to_currency,
            rate_date=rate_date, rate_type=rate_type,
        )
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError({'error': '同日同类型的该币种汇率已存在'})
        return attrs
