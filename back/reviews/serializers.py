from rest_framework import serializers
from .models import Review, ReviewLike


class ReviewListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    merchant_name = serializers.SerializerMethodField()
    product_name = serializers.CharField(source='product.title', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    image_urls = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id', 'user', 'user_name', 'merchant', 'merchant_name',
            'product', 'product_name', 'order', 'order_number',
            'rating', 'content', 'image_urls', 'status', 'status_display',
            'merchant_reply', 'merchant_reply_at', 'like_count', 'created_at',
        ]

    def get_image_urls(self, obj):
        if obj.images.exists():
            return [img.url for img in obj.images.all() if img.url]
        return []

    def get_merchant_name(self, obj):
        return obj.merchant.name if obj.merchant else '自营'


class ReviewDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    user_avatar = serializers.SerializerMethodField()
    merchant_name = serializers.SerializerMethodField()
    product_name = serializers.CharField(source='product.title', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    image_urls = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'user', 'user_name', 'user_avatar', 'merchant', 'merchant_name',
            'product', 'product_name', 'order_number', 'rating', 'content',
            'image_urls', 'status', 'status_display', 'merchant_reply', 'merchant_reply_at',
            'like_count', 'is_liked', 'created_at', 'updated_at',
        ]

    def get_user_avatar(self, obj):
        return None  # Placeholder for future avatar field

    def get_merchant_name(self, obj):
        return obj.merchant.name if obj.merchant else '自营'

    def get_image_urls(self, obj):
        if obj.images.exists():
            return [img.url for img in obj.images.all() if img.url]
        return []

    def get_is_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.likes.filter(user=request.user).exists()
        return False


class ReviewCreateSerializer(serializers.ModelSerializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Review
        fields = ['order', 'product', 'rating', 'content', 'images']
        extra_kwargs = {
            'content': {'required': False, 'allow_blank': True},
            'product': {'required': False, 'allow_null': True},
        }

    @staticmethod
    def _order_product_ids(order):
        """订单（含拆单子单）涉及的商品 ID 集合。"""
        ids = set(order.items.values_list('product_id', flat=True))
        for sub in order.sub_orders.all():
            ids |= set(sub.items.values_list('product_id', flat=True))
        return {pid for pid in ids if pid}

    def validate_order(self, order):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user is None or not user.is_authenticated:
            raise serializers.ValidationError('请先登录')
        if order.user_id != user.id:
            raise serializers.ValidationError('订单不存在')
        if order.status != 'delivered':
            raise serializers.ValidationError('订单完成后才能评价')
        return order

    def validate(self, attrs):
        order = attrs.get('order') or getattr(self.instance, 'order', None)
        product = attrs.get('product')
        if order is not None and product is not None:
            if product.id not in self._order_product_ids(order):
                raise serializers.ValidationError({'product': '商品不在该订单中'})
        elif order is not None and not attrs.get('product'):
            # 单商品订单自动关联商品，便于商品详情页聚合
            product_ids = self._order_product_ids(order)
            if len(product_ids) == 1:
                from products.models import Product
                attrs['product'] = Product.objects.filter(pk=next(iter(product_ids))).first()
        return attrs

    def create(self, validated_data):
        image_ids = validated_data.pop('images', [])
        validated_data['user'] = self.context['request'].user
        # 自营订单无商户时兜底为空；评价先进入待审核，审核通过后展示
        order = validated_data['order']
        validated_data['merchant'] = order.merchant
        validated_data['status'] = 'pending_review'

        review = Review.objects.create(**validated_data)
        if image_ids:
            review.images.set(image_ids)
        return review

    def update(self, instance, validated_data):
        # 编辑后重新进入待审核；订单与用户不可变更
        validated_data.pop('order', None)
        validated_data.pop('merchant', None)
        validated_data.pop('user', None)
        images = validated_data.pop('images', None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.status = 'pending_review'
        instance.save()
        if images is not None:
            instance.images.set(images)
        return instance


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
