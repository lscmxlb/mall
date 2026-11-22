from rest_framework import serializers

from .models import Coupon, CouponUser, CouponUsageLog


class CouponSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Coupon
        fields = '__all__'
        read_only_fields = ['used_count', 'created_at', 'updated_at']


class CouponUserSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    coupon_name = serializers.CharField(source='coupon.name', read_only=True)
    coupon_code = serializers.CharField(source='coupon.code', read_only=True)
    coupon_type = serializers.CharField(source='coupon.type', read_only=True)
    coupon_value = serializers.DecimalField(source='coupon.value', max_digits=10, decimal_places=2, read_only=True)
    min_order_amount = serializers.DecimalField(
        source='coupon.min_order_amount', max_digits=10, decimal_places=2, read_only=True,
    )
    coupon_max_discount = serializers.DecimalField(
        source='coupon.max_discount', max_digits=10, decimal_places=2, read_only=True, allow_null=True,
    )
    coupon_description = serializers.CharField(source='coupon.description', read_only=True)
    coupon_start_at = serializers.DateTimeField(source='coupon.start_at', read_only=True)
    coupon_end_at = serializers.DateTimeField(source='coupon.end_at', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True, allow_null=True)

    class Meta:
        model = CouponUser
        fields = [
            'id', 'coupon', 'coupon_name', 'coupon_code', 'coupon_type', 'coupon_value',
            'min_order_amount', 'coupon_max_discount', 'coupon_description',
            'coupon_start_at', 'coupon_end_at', 'status', 'status_display',
            'order', 'order_number', 'used_at', 'created_at',
        ]
        read_only_fields = ['created_at', 'used_at', 'order', 'status']


class CouponUsageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CouponUsageLog
        fields = '__all__'
        read_only_fields = ['created_at']
