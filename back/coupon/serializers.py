from rest_framework import serializers
from .models import Coupon, CouponUser, CouponUsageLog


class CouponSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Coupon
        fields = '__all__'
        read_only_fields = ['used_count', 'created_at', 'updated_at']


class CouponUserSerializer(serializers.ModelSerializer):
    coupon_name = serializers.CharField(source='coupon.name', read_only=True)
    coupon_code = serializers.CharField(source='coupon.code', read_only=True)
    coupon_type = serializers.CharField(source='coupon.type', read_only=True)
    coupon_value = serializers.DecimalField(source='coupon.value', max_digits=10, decimal_places=2, read_only=True)
    min_order_amount = serializers.DecimalField(source='coupon.min_order_amount', max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CouponUser
        fields = '__all__'
        read_only_fields = ['created_at']


class CouponUsageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CouponUsageLog
        fields = '__all__'
        read_only_fields = ['created_at']
