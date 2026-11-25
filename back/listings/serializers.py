from rest_framework import serializers

from .models import DouyinListing, WechatChannelsListing, XiaohongshuListing


class ChannelListingSerializerBase(serializers.ModelSerializer):
    """自媒体渠道 listing 序列化基类（三渠道字段一致，仅模型不同）。

    DRF 的 ModelSerializer 必须有 Meta.model，故基类以抖音模型占位；
    实际使用一律走下方三个子类（各自声明自己的 model）。
    """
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


class DouyinListingSerializer(ChannelListingSerializerBase):
    class Meta(ChannelListingSerializerBase.Meta):
        model = DouyinListing


class WechatChannelsListingSerializer(ChannelListingSerializerBase):
    class Meta(ChannelListingSerializerBase.Meta):
        model = WechatChannelsListing


class XiaohongshuListingSerializer(ChannelListingSerializerBase):
    class Meta(ChannelListingSerializerBase.Meta):
        model = XiaohongshuListing