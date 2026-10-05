from rest_framework import serializers
from .models import MerchantCategory, Merchant, MerchantStaff, MerchantApplication
from content.serializers import MediaFileSerializer, TagSerializer


class MerchantCategorySerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    icon = MediaFileSerializer(read_only=True)

    class Meta:
        model = MerchantCategory
        fields = '__all__'

    def get_children(self, obj):
        if obj.children.exists():
            return MerchantCategorySerializer(obj.children.all(), many=True).data
        return []


class MerchantListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Merchant
        fields = [
            'id', 'name', 'slug', 'description', 'phone', 'status',
            'category', 'category_name', 'rating', 'review_count', 'order_count',
            'commission_rate', 'city', 'district', 'address',
            'is_delivery', 'delivery_fee', 'min_order_amount',
            'logo_url', 'created_at',
        ]

    def get_logo_url(self, obj):
        if obj.logo:
            return obj.logo.url or None
        return None


class MerchantDetailSerializer(serializers.ModelSerializer):
    category = MerchantCategorySerializer(read_only=True)
    logo = MediaFileSerializer(read_only=True)
    banner = MediaFileSerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    category_id = serializers.IntegerField(write_only=True, required=False)
    tag_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )

    class Meta:
        model = Merchant
        fields = '__all__'
        read_only_fields = ['rating', 'review_count', 'order_count', 'approved_at', 'approved_by']

    def create(self, validated_data):
        tag_ids = validated_data.pop('tag_ids', [])
        merchant = Merchant.objects.create(**validated_data)
        if tag_ids:
            merchant.tags.set(tag_ids)
        return merchant

    def update(self, instance, validated_data):
        tag_ids = validated_data.pop('tag_ids', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if tag_ids is not None:
            instance.tags.set(tag_ids)
        return instance


class MerchantCreateSerializer(serializers.ModelSerializer):
    """平台管理员创建商户"""
    category_id = serializers.IntegerField(write_only=True)
    tag_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Merchant
        fields = [
            'name', 'slug', 'description', 'phone', 'category_id', 'tag_ids',
            'address', 'city', 'district', 'latitude', 'longitude',
            'service_radius', 'business_hours', 'is_delivery', 'delivery_fee',
            'min_order_amount', 'commission_rate',
        ]

    def create(self, validated_data):
        tag_ids = validated_data.pop('tag_ids', [])
        validated_data['status'] = 'approved'
        validated_data['owner'] = self.context['request'].user
        merchant = Merchant.objects.create(**validated_data)
        if tag_ids:
            merchant.tags.set(tag_ids)
        return merchant


class MerchantStaffSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = MerchantStaff
        fields = ['id', 'merchant', 'user', 'user_name', 'user_email', 'role', 'permissions', 'created_at']
        read_only_fields = ['merchant']


class MerchantApplicationListSerializer(serializers.ModelSerializer):
    applicant_name = serializers.CharField(source='applicant.username', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = MerchantApplication
        fields = [
            'id', 'merchant_name', 'applicant', 'applicant_name',
            'category', 'category_name', 'status', 'city', 'created_at',
        ]


class MerchantApplicationDetailSerializer(serializers.ModelSerializer):
    applicant_name = serializers.CharField(source='applicant.username', read_only=True)
    category = MerchantCategorySerializer(read_only=True)
    category_id = serializers.IntegerField(write_only=True, required=False)
    business_license_data = MediaFileSerializer(source='business_license', read_only=True)
    id_card_front_data = MediaFileSerializer(source='id_card_front', read_only=True)
    id_card_back_data = MediaFileSerializer(source='id_card_back', read_only=True)

    class Meta:
        model = MerchantApplication
        exclude = ['applicant', 'reviewed_at', 'reviewed_by', 'created_merchant']

    def create(self, validated_data):
        validated_data['applicant'] = self.context['request'].user
        return super().create(validated_data)
