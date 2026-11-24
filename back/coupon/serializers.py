from rest_framework import serializers

from .models import Coupon, CouponChain, CouponChainSlot, CouponShare, CouponUser, CouponUsageLog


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
    coupon_gift_buckets = serializers.IntegerField(source='coupon.gift_buckets', read_only=True)
    coupon_share_enabled = serializers.BooleanField(source='coupon.share_enabled', read_only=True)
    coupon_share_reward_points = serializers.IntegerField(
        source='coupon.share_reward_points', read_only=True,
    )
    share_code = serializers.SerializerMethodField()
    order_number = serializers.CharField(source='order.order_number', read_only=True, allow_null=True)

    class Meta:
        model = CouponUser
        fields = [
            'id', 'coupon', 'coupon_name', 'coupon_code', 'coupon_type', 'coupon_value',
            'min_order_amount', 'coupon_max_discount', 'coupon_description',
            'coupon_start_at', 'coupon_end_at', 'coupon_gift_buckets',
            'coupon_share_enabled', 'coupon_share_reward_points', 'share_code',
            'status', 'status_display', 'is_locked',
            'order', 'order_number', 'used_at', 'created_at',
        ]
        read_only_fields = ['created_at', 'used_at', 'order', 'status']

    def get_share_code(self, obj):
        share = obj.shares.order_by('-id').first()
        return share.code if share else ''


class CouponUsageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CouponUsageLog
        fields = '__all__'
        read_only_fields = ['created_at']


class CouponChainSlotSerializer(serializers.ModelSerializer):
    coupon_name = serializers.CharField(source='coupon.name', read_only=True)
    coupon_type = serializers.CharField(source='coupon.type', read_only=True)

    class Meta:
        model = CouponChainSlot
        fields = ['id', 'coupon', 'coupon_name', 'coupon_type', 'sort', 'unlock_after_use']


class CouponChainSerializer(serializers.ModelSerializer):
    customer_group_name = serializers.CharField(source='customer_group.name', read_only=True, default='')
    product_name = serializers.CharField(source='product.title', read_only=True, default='')
    slots = CouponChainSlotSerializer(many=True, read_only=True)

    class Meta:
        model = CouponChain
        fields = [
            'id', 'name', 'code', 'customer_group', 'customer_group_name',
            'product', 'product_name', 'status', 'remark', 'slots',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class CouponShareSerializer(serializers.ModelSerializer):
    coupon_name = serializers.CharField(source='coupon_user.coupon.name', read_only=True)
    owner_name = serializers.CharField(source='coupon_user.user.username', read_only=True)
    claimed_by_name = serializers.CharField(source='claimed_by.username', read_only=True, default='')

    class Meta:
        model = CouponShare
        fields = [
            'id', 'code', 'coupon_user', 'coupon_name', 'owner_name',
            'claimed_by', 'claimed_by_name', 'claimed_at', 'created_at',
        ]
        read_only_fields = ['code', 'claimed_by', 'claimed_at', 'created_at']


class CouponIssueSerializer(serializers.Serializer):
    coupon = serializers.IntegerField()
    user_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_empty=False)
    group = serializers.IntegerField(required=False)
    chain = serializers.IntegerField(required=False)
