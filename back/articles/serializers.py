from rest_framework import serializers
from django.contrib.auth import get_user_model
from content.serializers import CategorySerializer, TagSerializer, MediaFileSerializer
from .models import Article, ArticleComment

User = get_user_model()

class ArticleSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    updated_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    categories = CategorySerializer(many=True, read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    featured_image = MediaFileSerializer(read_only=True)
    
    class Meta:
        model = Article
        fields = [
            'id', 'title', 'slug', 'summary', 'content',
            'status', 'published_at', 'created_by', 'updated_by',
            'created_at', 'updated_at', 'categories', 'tags',
            'featured_image', 'read_time', 'views'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']

class ArticleCreateSerializer(serializers.ModelSerializer):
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
        model = Article
        fields = [
            'title', 'summary', 'content', 'status',
            'published_at', 'categories', 'tags', 'featured_image',
            'read_time'
        ]
    
    def create(self, validated_data):
        categories = validated_data.pop('categories', [])
        tags = validated_data.pop('tags', [])
        featured_image_id = validated_data.pop('featured_image', None)
        
        article = Article.objects.create(**validated_data)
        
        if categories:
            article.categories.set(categories)
        if tags:
            article.tags.set(tags)
        if featured_image_id:
            try:
                image = MediaFile.objects.get(id=featured_image_id)
                article.featured_image = image
                article.save()
            except MediaFile.DoesNotExist:
                pass
        
        return article

class ArticleCommentSerializer(serializers.ModelSerializer):
    author = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    author_name = serializers.CharField(source='author.username', read_only=True)
    author_email = serializers.EmailField(source='author.email', read_only=True)
    parent = serializers.PrimaryKeyRelatedField(queryset=ArticleComment.objects.all(), required=False)
    
    class Meta:
        model = ArticleComment
        fields = [
            'id', 'article', 'author', 'author_name', 'author_email',
            'content', 'parent', 'created_at', 'updated_at', 'status'
        ]
        read_only_fields = ['created_at', 'updated_at']