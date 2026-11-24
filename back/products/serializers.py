from rest_framework import serializers
from django.contrib.auth.models import User
from content.models import MediaFile
from content.serializers import CategorySerializer, TagSerializer, MediaFileSerializer
from listings.services import ensure_mall_listing
from warehouse.services import available_stock_map
from .models import Product, ProductImage, Sku
from .services import ensure_default_sku
from .content_safety import contains_base64_image, sanitize_product_html


class SkuSerializer(serializers.ModelSerializer):
    specs = serializers.SerializerMethodField()
    spec_display = serializers.SerializerMethodField()
    stock = serializers.SerializerMethodField()

    class Meta:
        model = Sku
        fields = [
            'id', 'code', 'price', 'original_price', 'cost', 'weight', 'barcode',
            'specs', 'spec_display', 'stock', 'is_active',
        ]

    def get_specs(self, obj):
        return [{'id': v.id, 'name': v.name} for v in obj.specs.all()]

    def get_spec_display(self, obj):
        return ' / '.join(v.name for v in obj.specs.all())

    def get_stock(self, obj):
        stock_map = self.context.get('sku_stock_map')
        if stock_map is not None:
            return stock_map.get(obj.id, 0)
        from warehouse.services import available_stock
        return available_stock(obj)


class ProductSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    updated_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    categories = CategorySerializer(many=True, read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    featured_image = MediaFileSerializer(read_only=True)
    material_type_display = serializers.CharField(source='get_material_type_display', read_only=True)
    tax_rate_name = serializers.CharField(source='tax_rate.name', read_only=True, default='')
    uom_name = serializers.CharField(source='uom.name', read_only=True, default='')
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True, default='')
    is_featured = serializers.SerializerMethodField()
    listing_status = serializers.SerializerMethodField()
    merchant_id = serializers.SerializerMethodField()
    merchant_name = serializers.SerializerMethodField()
    skus = serializers.SerializerMethodField()
    price_min = serializers.SerializerMethodField()
    price_max = serializers.SerializerMethodField()
    stock = serializers.SerializerMethodField()
    content = serializers.SerializerMethodField()
    water_config = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'summary', 'content',
            'status', 'published_at', 'created_by', 'updated_by',
            'created_at', 'updated_at', 'categories', 'tags',
            'featured_image', 'material_type', 'material_type_display', 'has_specs',
            'weight', 'dimensions', 'is_featured', 'listing_status',
            'merchant_id', 'merchant_name', 'tax_rate', 'tax_rate_name',
            'uom', 'uom_name', 'uom_symbol',
            'min_order_quantity', 'max_purchase_quantity',
            'video_url', 'share_image_url', 'origin', 'manufacturer',
            'approval_number', 'batch_number', 'params', 'service_tags',
            'visible_group', 'water_config', 'skus', 'price_min', 'price_max', 'stock',
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']

    def get_content(self, obj):
        return sanitize_product_html(obj.content, self.context.get('request'))

    def get_water_config(self, obj):
        config = getattr(obj, 'water_config', None)
        if config is None:
            return None
        request = self.context.get('request')
        if config.status is False and not (
            request and request.user.is_authenticated and request.user.is_staff
        ):
            return None
        from water.serializers import WaterProductConfigSerializer

        return WaterProductConfigSerializer(config, context=self.context).data

    def get_is_featured(self, obj):
        listing = getattr(obj, 'mall_listing', None)
        return bool(listing and listing.is_featured)

    def get_listing_status(self, obj):
        listing = getattr(obj, 'mall_listing', None)
        return listing.status if listing else None

    def get_merchant_id(self, obj):
        listing = getattr(obj, 'mall_listing', None)
        return listing.merchant_id if listing else None

    def get_merchant_name(self, obj):
        listing = getattr(obj, 'mall_listing', None)
        return listing.merchant.name if listing and listing.merchant else None

    def _stock_info(self, obj):
        # 暂存于实例，避免同一商品多次查询 SKU 与库存
        cached = getattr(obj, '_stock_info_cache', None)
        if cached is None:
            skus = [s for s in obj.skus.all() if s.is_active]
            stock_map = available_stock_map([s.id for s in skus]) if skus else {}
            cached = (skus, stock_map)
            obj._stock_info_cache = cached
        return cached

    def get_skus(self, obj):
        skus, stock_map = self._stock_info(obj)
        return SkuSerializer(skus, many=True, context={**self.context, 'sku_stock_map': stock_map}).data

    def get_price_min(self, obj):
        skus, _ = self._stock_info(obj)
        return str(min((s.price for s in skus), default=0))

    def get_price_max(self, obj):
        skus, _ = self._stock_info(obj)
        return str(max((s.price for s in skus), default=0))

    def get_stock(self, obj):
        _, stock_map = self._stock_info(obj)
        return sum(stock_map.values())


class ProductListSerializer(ProductSerializer):
    """列表用序列化器：不返回体积较大的详情与参数。"""

    class Meta(ProductSerializer.Meta):
        fields = [
            field for field in ProductSerializer.Meta.fields
            if field not in ('content', 'params')
        ]


class SkuWriteSerializer(serializers.Serializer):
    """SKU 写入契约（商品创建时随体提交）。"""
    id = serializers.IntegerField(required=False)
    code = serializers.CharField(required=False, allow_blank=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    original_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    cost = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    weight = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    barcode = serializers.CharField(required=False, allow_blank=True, default='')
    spec_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    is_active = serializers.BooleanField(required=False, default=True)


class ProductCreateSerializer(serializers.ModelSerializer):
    categories = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )
    tags = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )
    featured_image = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    is_featured = serializers.BooleanField(required=False)
    skus = SkuWriteSerializer(many=True, write_only=True, required=False)
    price = serializers.DecimalField(
        max_digits=10, decimal_places=2, write_only=True, required=False,
        help_text='无规格商品默认 SKU 价格（未提供 skus 时使用）',
    )
    params = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True,
        help_text='商品参数 [{name, value}]，最多 30 条',
    )
    service_tags = serializers.ListField(
        child=serializers.CharField(allow_blank=True), required=False, allow_empty=True,
        help_text='服务保障标签，最多 8 个',
    )

    class Meta:
        model = Product
        fields = [
            'title', 'summary', 'content', 'status',
            'published_at', 'categories', 'tags', 'featured_image',
            'material_type', 'has_specs', 'weight', 'dimensions', 'is_featured',
            'min_order_quantity', 'max_purchase_quantity', 'skus', 'price', 'tax_rate', 'uom',
            'video_url', 'share_image_url', 'origin', 'manufacturer',
            'approval_number', 'batch_number',
            'params', 'service_tags', 'visible_group',
        ]

    def validate_content(self, value):
        if contains_base64_image(value):
            raise serializers.ValidationError('请使用工具栏上传图片后再保存，不支持 base64 内嵌图片')
        cleaned = sanitize_product_html(value)
        if len(cleaned) > 200_000:
            raise serializers.ValidationError('商品详情内容超过 200000 字符上限')
        return cleaned

    def validate_params(self, value):
        if not value:
            return []
        if len(value) > 30:
            raise serializers.ValidationError('商品参数最多 30 条')
        normalized = []
        for index, item in enumerate(value, start=1):
            if not isinstance(item, dict):
                raise serializers.ValidationError(f'第 {index} 条参数格式不正确')
            name = str(item.get('name') or '').strip()
            param_value = str(item.get('value') or '').strip()
            if not name:
                raise serializers.ValidationError(f'第 {index} 条参数名称不能为空')
            if len(name) > 50:
                raise serializers.ValidationError(f'第 {index} 条参数名称不能超过 50 字')
            if len(param_value) > 500:
                raise serializers.ValidationError(f'第 {index} 条参数值不能超过 500 字')
            normalized.append({'name': name, 'value': param_value})
        return normalized

    def validate_service_tags(self, value):
        if not value:
            return []
        tags = []
        for index, raw in enumerate(value, start=1):
            tag = str(raw or '').strip()
            if not tag:
                continue
            if len(tag) > 20:
                raise serializers.ValidationError(f'第 {index} 个服务保障标签不能超过 20 字')
            if tag not in tags:
                tags.append(tag)
        if len(tags) > 8:
            raise serializers.ValidationError('服务保障标签最多 8 个')
        return tags

    def validate(self, attrs):
        skus = attrs.get('skus')
        has_specs = attrs.get('has_specs', getattr(self.instance, 'has_specs', False))
        if not skus and not has_specs and not attrs.get('price'):
            # 编辑时价格经 SKU 保存接口维护，不在此强制
            if self.instance is None:
                raise serializers.ValidationError('无规格商品必须提供价格（price 或 skus）')
        return attrs

    def create(self, validated_data):
        categories = validated_data.pop('categories', [])
        tags = validated_data.pop('tags', [])
        featured_image_id = validated_data.pop('featured_image', None)
        skus_data = validated_data.pop('skus', [])
        default_price = validated_data.pop('price', None)
        is_featured = validated_data.pop('is_featured', None)

        product = Product.objects.create(**validated_data)

        if categories:
            product.categories.set(categories)
        if tags:
            product.tags.set(tags)
        if featured_image_id:
            try:
                product.featured_image = MediaFile.objects.get(id=featured_image_id)
                product.save(update_fields=['featured_image'])
            except MediaFile.DoesNotExist:
                pass

        if is_featured:
            listing = ensure_mall_listing(product)
            listing.is_featured = True
            listing.save(update_fields=['is_featured', 'updated_at'])

        if skus_data:
            for item in skus_data:
                spec_ids = item.pop('spec_ids', [])
                sku = Sku.objects.create(product=product, **item)
                if spec_ids:
                    sku.specs.set(spec_ids)
        elif not product.has_specs:
            fields = {'price': default_price}
            if validated_data.get('weight') is not None:
                fields['weight'] = validated_data['weight']
            ensure_default_sku(product, **fields)

        return product

    def update(self, instance, validated_data):
        is_featured = validated_data.pop('is_featured', None)
        featured_image_id = validated_data.pop('featured_image', serializers.empty)
        instance = super().update(instance, validated_data)
        if featured_image_id is not serializers.empty:
            # featured_image 是 IntegerField，必须在这里换成实例；直接交给
            # super().update 会把 int 赋给 FK，抛 ValueError 变成 500。
            image = None
            if featured_image_id:
                image = MediaFile.objects.filter(id=featured_image_id).first()
            if not featured_image_id or image is not None:
                instance.featured_image = image
                instance.save(update_fields=['featured_image'])
        if is_featured is not None:
            listing = ensure_mall_listing(instance)
            if listing.is_featured != is_featured:
                listing.is_featured = is_featured
                listing.save(update_fields=['is_featured', 'updated_at'])
        return instance


class ProductImageSerializer(serializers.ModelSerializer):
    image = MediaFileSerializer(read_only=True)

    class Meta:
        model = ProductImage
        fields = ['id', 'product', 'image', 'is_primary', 'sort_order']
        read_only_fields = ['created_at', 'updated_at']
