"""知识库序列化（M4-10）。"""
from rest_framework import serializers

from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    Synonym,
    StopWord,
)


class CategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source='parent.name', read_only=True, default='')
    entry_count = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeCategory
        fields = [
            'id', 'code', 'name', 'parent', 'parent_name', 'description',
            'sort_order', 'is_active', 'entry_count', 'created_at',
        ]

    def get_entry_count(self, obj):
        return obj.entries.count()


class CategoryWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    parent_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    sort_order = serializers.IntegerField(required=False, min_value=0)
    is_active = serializers.BooleanField(required=False)


class CommentSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeComment
        fields = [
            'id', 'entry', 'body', 'is_internal', 'created_by',
            'created_by_name', 'created_at',
        ]

    def get_created_by_name(self, obj):
        user = obj.created_by
        if user is None:
            return ''
        return user.get_full_name() or user.username


class EntryListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    entry_type_display = serializers.CharField(
        source='get_entry_type_display', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True)
    author_name = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()
    snippet = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeEntry
        fields = [
            'id', 'code', 'title', 'category', 'category_name', 'entry_type',
            'entry_type_display', 'tags', 'status', 'status_display', 'source_url',
            'view_count', 'published_at', 'author_name', 'comment_count',
            'score', 'snippet', 'created_at', 'updated_at',
        ]

    def get_author_name(self, obj):
        if obj.created_by is None:
            return ''
        return obj.created_by.get_full_name() or obj.created_by.username

    def get_comment_count(self, obj):
        return obj.comments.count()

    def get_score(self, obj):
        return getattr(obj, 'search_score', None)

    def get_snippet(self, obj):
        return getattr(obj, 'search_snippet', '')


class EntrySerializer(EntryListSerializer):
    comments = CommentSerializer(many=True, read_only=True)
    content = serializers.CharField(read_only=True)

    class Meta(EntryListSerializer.Meta):
        fields = EntryListSerializer.Meta.fields + ['content', 'comments']


class EntryWriteSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, max_length=200)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    entry_type = serializers.ChoiceField(
        choices=KnowledgeEntry.EntryType.choices, required=False)
    content = serializers.CharField(required=False, allow_blank=True)
    tags = serializers.CharField(required=False, allow_blank=True, max_length=300)
    source_url = serializers.CharField(required=False, allow_blank=True, max_length=500)


class CommentWriteSerializer(serializers.Serializer):
    body = serializers.CharField()
    is_internal = serializers.BooleanField(required=False, default=False)


class SynonymSerializer(serializers.ModelSerializer):
    class Meta:
        model = Synonym
        fields = ['id', 'term', 'synonyms', 'is_active', 'created_at']


class SynonymWriteSerializer(serializers.Serializer):
    term = serializers.CharField()
    synonyms = serializers.CharField()


class StopWordSerializer(serializers.ModelSerializer):
    class Meta:
        model = StopWord
        fields = ['id', 'word', 'is_active']


class StopWordWriteSerializer(serializers.Serializer):
    word = serializers.CharField()
