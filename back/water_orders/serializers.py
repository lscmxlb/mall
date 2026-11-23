from rest_framework import serializers

from .models import WaterOrderDetail


class WaterOrderDetailSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    order_status = serializers.CharField(source='order.status', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True)
    product_title = serializers.CharField(source='product.title', read_only=True)
    face_name = serializers.CharField(source='stored_card_face.name', read_only=True)
    delivery_order_sn = serializers.CharField(source='delivery_order.order_sn', read_only=True)

    class Meta:
        model = WaterOrderDetail
        fields = (
            'id', 'order', 'order_number', 'order_status', 'store', 'store_name',
            'product', 'product_title', 'delivery_type', 'total_buckets',
            'prepaid_buckets', 'deposit_count', 'deposit_amount', 'delivery_fee',
            'address_name', 'address_phone', 'province', 'city', 'district',
            'address_detail', 'lat', 'lng', 'floor', 'has_elevator', 'pay_type',
            'stored_card_face', 'face_name', 'delivery_order', 'delivery_order_sn',
            'remark', 'created_by', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class WaterOrderDetailWriteSerializer(serializers.Serializer):
    order = serializers.IntegerField(min_value=1)
    store = serializers.PrimaryKeyRelatedField(
        queryset=WaterOrderDetail._meta.get_field('store').related_model.objects.all(),
        required=False, allow_null=True,
    )
    product = serializers.PrimaryKeyRelatedField(
        queryset=WaterOrderDetail._meta.get_field('product').related_model.objects.all(),
        required=False, allow_null=True,
    )
    delivery_type = serializers.ChoiceField(choices=[1, 2], required=False, default=2)
    total_buckets = serializers.IntegerField(min_value=0, required=False)
    prepaid_buckets = serializers.IntegerField(min_value=0, required=False)
    deposit_count = serializers.IntegerField(min_value=0, required=False)
    deposit_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    delivery_fee = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    address_name = serializers.CharField(max_length=64, required=False, allow_blank=True)
    address_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    province = serializers.CharField(max_length=32, required=False, allow_blank=True)
    city = serializers.CharField(max_length=32, required=False, allow_blank=True)
    district = serializers.CharField(max_length=32, required=False, allow_blank=True)
    address_detail = serializers.CharField(max_length=255, required=False, allow_blank=True)
    lat = serializers.DecimalField(max_digits=10, decimal_places=6, required=False)
    lng = serializers.DecimalField(max_digits=10, decimal_places=6, required=False)
    floor = serializers.IntegerField(min_value=1, required=False)
    has_elevator = serializers.BooleanField(required=False)
    pay_type = serializers.IntegerField(min_value=1, max_value=2, required=False)
    stored_card_face = serializers.PrimaryKeyRelatedField(
        queryset=WaterOrderDetail._meta.get_field('stored_card_face').related_model.objects.all(),
        required=False, allow_null=True,
    )
    remark = serializers.CharField(max_length=255, required=False, allow_blank=True)