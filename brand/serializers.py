from rest_framework import serializers
from .models import BrandCategory, Brand


class BrandCategorySerializer(serializers.ModelSerializer):
    brand_count = serializers.SerializerMethodField()

    class Meta:
        model = BrandCategory
        fields = '__all__'

    def get_brand_count(self, obj):
        return obj.brands.filter(is_active=True).count()


class BrandSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = Brand
        fields = '__all__'
