from rest_framework import serializers
from .models import Review, ReviewLike


class ReviewListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True)
    image_urls = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id', 'user', 'user_name', 'merchant', 'merchant_name',
            'product', 'product_name', 'rating', 'content',
            'image_urls', 'status', 'merchant_reply', 'merchant_reply_at',
            'like_count', 'created_at',
        ]

    def get_image_urls(self, obj):
        if obj.images.exists():
            return [img.file.url for img in obj.images.all() if img.file]
        return []


class ReviewDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    user_avatar = serializers.SerializerMethodField()
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    product_name = serializers.CharField(source='product.title', read_only=True)
    image_urls = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'user', 'user_name', 'user_avatar', 'merchant', 'merchant_name',
            'product', 'product_name', 'order_number', 'rating', 'content',
            'image_urls', 'status', 'merchant_reply', 'merchant_reply_at',
            'like_count', 'is_liked', 'created_at', 'updated_at',
        ]

    def get_user_avatar(self, obj):
        return None  # Placeholder for future avatar field

    def get_image_urls(self, obj):
        if obj.images.exists():
            return [img.file.url for img in obj.images.all() if img.file]
        return []

    def get_is_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.likes.filter(user=request.user).exists()
        return False


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['order', 'rating', 'content', 'images']

    def create(self, validated_data):
        image_ids = validated_data.pop('images', [])
        validated_data['user'] = self.context['request'].user

        # Auto-set merchant from order
        order = validated_data['order']
        validated_data['merchant'] = order.merchant

        review = Review.objects.create(**validated_data)
        if image_ids:
            review.images.set(image_ids)

        # Update merchant rating
        self._update_merchant_rating(order.merchant)
        return review

    def _update_merchant_rating(self, merchant):
        """自动计算商户平均评分"""
        from django.db.models import Avg
        result = Review.objects.filter(
            merchant=merchant, status='published'
        ).aggregate(avg_rating=Avg('rating'))
        if result['avg_rating']:
            merchant.rating = round(result['avg_rating'], 2)
            merchant.review_count = Review.objects.filter(
                merchant=merchant, status='published'
            ).count()
            merchant.save(update_fields=['rating', 'review_count'])


class ReviewReplySerializer(serializers.ModelSerializer):
    """商户回复评价"""
    class Meta:
        model = Review
        fields = ['merchant_reply']

    def update(self, instance, validated_data):
        from django.utils import timezone
        instance.merchant_reply = validated_data.get('merchant_reply', '')
        instance.merchant_reply_at = timezone.now()
        instance.save(update_fields=['merchant_reply', 'merchant_reply_at'])
        return instance


class ReviewLikeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewLike
        fields = ['id', 'review', 'user', 'created_at']
        read_only_fields = ['user']

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        review_like, created = ReviewLike.objects.get_or_create(
            review=validated_data['review'],
            user=validated_data['user']
        )
        if created:
            # Update like count
            review = validated_data['review']
            review.like_count = review.likes.count()
            review.save(update_fields=['like_count'])
        else:
            # Unlike
            review_like.delete()
            review = validated_data['review']
            review.like_count = max(0, review.likes.count())
            review.save(update_fields=['like_count'])
        return review_like
