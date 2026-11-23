from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    MemberCard,
    MemberCardBatch,
    StoredCard,
    StoredCardBatch,
    StoredCardFace,
    StoredCardReward,
)

User = get_user_model()


class StoredCardFaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoredCardFace
        fields = (
            'id', 'name', 'face_value', 'sale_price', 'product', 'reward_ratio',
            'status', 'created_at', 'updated_at',
        )
        read_only_fields = ('created_at', 'updated_at')


class StoredCardBatchSerializer(serializers.ModelSerializer):
    face_name = serializers.CharField(source='face.name', read_only=True)
    owner_username = serializers.CharField(source='owner.username', read_only=True)
    card_count = serializers.SerializerMethodField()
    pending_count = serializers.SerializerMethodField()
    redeemed_count = serializers.SerializerMethodField()

    class Meta:
        model = StoredCardBatch
        fields = (
            'id', 'batch_no', 'face', 'face_name', 'face_value', 'total', 'owner',
            'owner_username', 'owner_level_id', 'owner_name', 'division_uid',
            'reward_ratio', 'enabled_status', 'enable_time', 'expire_time',
            'operator', 'card_count', 'pending_count', 'redeemed_count',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'batch_no', 'face_value', 'owner_name', 'enabled_status', 'enable_time',
            'expire_time', 'operator', 'created_at', 'updated_at',
        )

    def get_card_count(self, obj):
        return getattr(obj, 'card_count', obj.cards.count())

    def get_pending_count(self, obj):
        return getattr(obj, 'pending_count', obj.cards.filter(status=0).count())

    def get_redeemed_count(self, obj):
        return getattr(obj, 'redeemed_count', obj.cards.filter(status=1).count())


class StoredCardBatchCreateSerializer(serializers.Serializer):
    face = serializers.PrimaryKeyRelatedField(queryset=StoredCardFace.objects.all())
    total = serializers.IntegerField(min_value=1, max_value=10000)
    owner = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    owner_level_id = serializers.IntegerField(min_value=0, required=False, default=0)
    owner_name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    division_uid = serializers.IntegerField(min_value=0, required=False, default=0)
    reward_ratio = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    batch_no = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')


class StoredCardSerializer(serializers.ModelSerializer):
    face_name = serializers.CharField(source='face.name', read_only=True)
    batch_no = serializers.CharField(source='batch.batch_no', read_only=True)
    reward_amount = serializers.SerializerMethodField()

    class Meta:
        model = StoredCard
        fields = (
            'id', 'card_no', 'key_mask', 'source', 'batch', 'batch_no', 'face',
            'face_name', 'face_value', 'pay_order_id', 'pay_user', 'status',
            'redeem_user', 'redeem_time', 'expire_time', 'remark', 'reward_amount',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'card_no', 'key_mask', 'source', 'batch', 'face', 'face_value',
            'pay_order_id', 'pay_user', 'status', 'redeem_user', 'redeem_time',
            'expire_time', 'remark', 'created_at', 'updated_at',
        )

    def get_reward_amount(self, obj):
        reward = getattr(obj, 'reward', None)
        return str(reward.reward_amount) if reward else '0.00'


class StoredCardRedeemSerializer(serializers.Serializer):
    card_no = serializers.CharField(max_length=32, required=False, allow_blank=True)
    key = serializers.CharField(max_length=64, required=False, allow_blank=True, write_only=True)

    def validate(self, attrs):
        if not attrs.get('card_no') and not attrs.get('key'):
            raise serializers.ValidationError('卡号或卡密必填')
        return attrs


class StoredCardOnlineIssueSerializer(serializers.Serializer):
    face = serializers.PrimaryKeyRelatedField(queryset=StoredCardFace.objects.all())
    pay_order_id = serializers.IntegerField(min_value=1)
    pay_user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    expire_days = serializers.IntegerField(min_value=1, max_value=3650, required=False, default=360)


class StoredCardRewardSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source='owner.username', read_only=True)
    customer_username = serializers.CharField(source='customer.username', read_only=True)

    class Meta:
        model = StoredCardReward
        fields = (
            'id', 'card', 'card_no', 'batch', 'owner', 'owner_username',
            'owner_level_id', 'owner_name', 'division_uid', 'face_value',
            'reward_ratio', 'reward_amount', 'customer', 'customer_username',
            'created_at',
        )
        read_only_fields = fields


class MemberCardBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberCardBatch
        fields = (
            'id', 'title', 'total_num', 'use_start_time', 'use_end_time', 'use_day',
            'used_num', 'status', 'sort', 'qrcode', 'remark', 'created_at', 'updated_at',
        )
        read_only_fields = ('used_num', 'created_at', 'updated_at')


class MemberCardBatchCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=100)
    total = serializers.IntegerField(min_value=1, max_value=10000)
    use_start_time = serializers.DateTimeField(required=False, allow_null=True)
    use_end_time = serializers.DateTimeField(required=False, allow_null=True)
    use_day = serializers.IntegerField(min_value=0, required=False, default=0)
    status = serializers.IntegerField(min_value=0, max_value=1, required=False, default=0)
    sort = serializers.IntegerField(required=False, default=0)
    qrcode = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    remark = serializers.CharField(max_length=512, required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if attrs.get('use_start_time') and attrs.get('use_end_time') and attrs['use_end_time'] <= attrs['use_start_time']:
            raise serializers.ValidationError('体验结束时间必须晚于开始时间')
        return attrs


class MemberCardSerializer(serializers.ModelSerializer):
    batch_title = serializers.CharField(source='batch.title', read_only=True)
    use_username = serializers.CharField(source='use_user.username', read_only=True)

    class Meta:
        model = MemberCard
        fields = (
            'id', 'batch', 'batch_title', 'card_number', 'password_mask', 'use_user',
            'use_username', 'use_time', 'status', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class MemberCardRedeemSerializer(serializers.Serializer):
    card_number = serializers.CharField(max_length=20)
    password = serializers.CharField(max_length=32, write_only=True)