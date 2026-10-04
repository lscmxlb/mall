from rest_framework import serializers
from django.contrib.auth.models import User
from content.serializers import CategorySerializer, TagSerializer, MediaFileSerializer
from .models import Product, ProductImage

class ProductSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    updated_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    categories = CategorySerializer(many=True, read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    featured_image = MediaFileSerializer(read_only=True)
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'summary', 'content',
            'status', 'published_at', 'created_by', 'updated_by',
            'created_at', 'updated_at', 'categories', 'tags',
            'featured_image', 'price', 'original_price', 'stock',
            'sku', 'weight', 'dimensions', 'is_featured'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']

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
    featured_image = serializers.IntegerField(write_only=True, required=False)
    
    class Meta:
        model = Product
        fields = [
            'title', 'summary', 'content', 'status',
            'published_at', 'categories', 'tags', 'featured_image',
            'price', 'original_price', 'stock', 'sku',
            'weight', 'dimensions', 'is_featured'
        ]
    
    def create(self, validated_data):
        categories = validated_data.pop('categories', [])
        tags = validated_data.pop('tags', [])
        featured_image_id = validated_data.pop('featured_image', None)
        
        product = Product.objects.create(**validated_data)
        
        if categories:
            product.categories.set(categories)
        if tags:
            product.tags.set(tags)
        if featured_image_id:
            try:
                image = MediaFile.objects.get(id=featured_image_id)
                product.featured_image = image
                product.save()
            except MediaFile.DoesNotExist:
                pass
        
        return product

class ProductImageSerializer(serializers.ModelSerializer):
    image = MediaFileSerializer(read_only=True)
    
    class Meta:
        model = ProductImage
        fields = ['id', 'product', 'image', 'is_primary', 'sort_order']
        read_only_fields = ['created_at', 'updated_at']