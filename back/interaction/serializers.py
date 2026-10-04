from rest_framework import serializers
from .models import SearchHistory, GoodsBrowse, Message


class SearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchHistory
        fields = '__all__'


class GoodsBrowseSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.title', read_only=True)
    product_image = serializers.SerializerMethodField()
    product_price = serializers.SerializerMethodField()

    class Meta:
        model = GoodsBrowse
        fields = '__all__'

    def get_product_price(self, obj):
        return str(obj.product.min_price)

    def get_product_image(self, obj):
        if obj.product.featured_image:
            return obj.product.featured_image.url
        return ''


class MessageSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Message
        fields = '__all__'
        read_only_fields = ['is_read', 'read_at']


class MessageReadSerializer(serializers.Serializer):
    message_ids = serializers.ListField(child=serializers.IntegerField())
