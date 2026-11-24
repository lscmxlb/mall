from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Category, Tag, MediaFile

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name']

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'parent']
        read_only_fields = ['slug']

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name', 'slug']
        read_only_fields = ['slug']

class MediaFileSerializer(serializers.ModelSerializer):
    uploaded_by = UserSerializer(read_only=True)
    url = serializers.CharField(read_only=True)
    absolute_url = serializers.SerializerMethodField()
    storage = serializers.CharField(read_only=True)

    class Meta:
        model = MediaFile
        fields = [
            'id', 'title', 'file', 'url', 'absolute_url', 'storage', 'file_type', 'description',
            'uploaded_by', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'uploaded_by']

    def get_absolute_url(self, obj):
        url = obj.url
        if not url:
            return ''
        request = self.context.get('request')
        if request is not None and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url