from rest_framework import serializers

from .models import DouyinListing


class DouyinListingSerializer(serializers.ModelSerializer):
    product_title = serializers.CharField(source='product.title', read_only=True)
    price_min = serializers.DecimalField(
        source='product.min_price', max_digits=10, decimal_places=2, read_only=True,
    )
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = DouyinListing
        fields = [
            'id', 'product_id', 'product_title', 'price_min', 'image_url',
            'status', 'external_id', 'external_status',
            'last_synced_at', 'sync_message', 'created_at', 'updated_at',
        ]

    def get_image_url(self, obj):
        image = obj.product.featured_image
        return image.url if image else ''
