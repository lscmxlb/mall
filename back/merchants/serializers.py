from rest_framework import serializers

from content.serializers import MediaFileSerializer

from .models import Merchant


class MerchantListSerializer(serializers.ModelSerializer):
    """列表/内嵌引用（订单详情等）。"""
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Merchant
        fields = [
            'id', 'code', 'name', 'status', 'contact_name', 'phone',
            'commission_rate', 'logo_url', 'created_at',
        ]

    def get_logo_url(self, obj):
        return obj.logo.url if obj.logo else None


class MerchantDetailSerializer(serializers.ModelSerializer):
    logo = MediaFileSerializer(read_only=True)
    business_license = MediaFileSerializer(read_only=True)
    logo_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    business_license_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    owner_username = serializers.SerializerMethodField()

    class Meta:
        model = Merchant
        fields = [
            'id', 'code', 'name', 'logo', 'logo_id', 'description',
            'contact_name', 'phone', 'business_license', 'business_license_id',
            'license_number', 'status', 'status_display', 'commission_rate',
            'owner', 'owner_username', 'approved_at', 'approved_by', 'review_comment',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['code', 'approved_at', 'approved_by', 'owner']

    def get_owner_username(self, obj):
        return obj.owner.username if obj.owner_id else None

    def validate_commission_rate(self, value):
        if value is not None and not (0 <= value <= 1):
            raise serializers.ValidationError('佣金率需在 0~1 之间（如 0.05=5%）')
        return value

    def validate(self, attrs):
        from content.models import MediaFile

        for field, model_field in (('logo_id', 'logo'), ('business_license_id', 'business_license')):
            if field not in attrs:
                continue
            media_id = attrs.pop(field)
            if media_id:
                try:
                    attrs[model_field] = MediaFile.objects.get(pk=media_id)
                except MediaFile.DoesNotExist:
                    raise serializers.ValidationError({field: '素材不存在'})
            else:
                attrs[model_field] = None
        return attrs


class MerchantCreateSerializer(MerchantDetailSerializer):
    """创建档案（编码由服务层 D20 取号）。"""

    class Meta(MerchantDetailSerializer.Meta):
        fields = [
            'id', 'name', 'logo', 'logo_id', 'description',
            'contact_name', 'phone', 'business_license', 'business_license_id',
            'license_number', 'commission_rate', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def create(self, validated_data):
        from .services import create_merchant

        return create_merchant(**validated_data)


class MerchantAccountSerializer(serializers.Serializer):
    """主理人账号开通/重置（P4-5）：username + password。"""
    username = serializers.CharField(max_length=150, trim_whitespace=True)
    password = serializers.CharField(min_length=6, max_length=128, write_only=True)
