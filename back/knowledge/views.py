"""知识库 API（M4-10）。"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    StopWord,
    Synonym,
)
from .serializers import (
    CategorySerializer,
    CategoryWriteSerializer,
    CommentSerializer,
    CommentWriteSerializer,
    EntryListSerializer,
    EntrySerializer,
    EntryWriteSerializer,
    StopWordSerializer,
    StopWordWriteSerializer,
    SynonymSerializer,
    SynonymWriteSerializer,
)


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _ranked_page(request, rows):
    page = max(int(request.GET.get('page', 1)), 1)
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    entries = [row['entry'] for row in rows[start:start + page_size]]
    return Response({
        'count': len(rows), 'page': page, 'page_size': page_size,
        'results': EntryListSerializer(entries, many=True).data,
    })


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _obj(model, pk):
    return model.objects.filter(pk=pk).first() if pk else None


# ---------------------------------------------------------------------------
# 分类
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:category:view')
def category_list(request):
    qs = KnowledgeCategory.objects.select_related('parent')
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('sort_order', 'code'), CategorySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:category:manage')
def category_create(request):
    serializer = CategoryWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    parent = None
    if data.get('parent_id'):
        parent = _obj(KnowledgeCategory, data['parent_id'])
        if parent is None:
            return Response({'error': '上级分类不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        category = services.create_category(
            code=data.get('code', ''), name=data.get('name', ''), parent=parent,
            description=data.get('description', ''),
            sort_order=data.get('sort_order', 0),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:category:view')
def category_detail(request, pk):
    category = _obj(KnowledgeCategory, pk)
    if category is None:
        return Response({'error': '分类不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(CategorySerializer(category).data)
    if not _has(request, 'knowledge:category:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_category(category)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    serializer = CategoryWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'parent_id' in data:
        parent_id = data.pop('parent_id')
        parent = None
        if parent_id:
            parent = _obj(KnowledgeCategory, parent_id)
            if parent is None:
                return Response({'error': '上级分类不存在'}, status=status.HTTP_404_NOT_FOUND)
        data['parent'] = parent
    data.pop('code', None)
    try:
        services.update_category(category, **data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(CategorySerializer(category).data)


# ---------------------------------------------------------------------------
# 条目
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:view')
def entry_list(request):
    qs = KnowledgeEntry.objects.select_related('category')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('category'):
        qs = qs.filter(category_id=request.GET['category'])
    if request.GET.get('type'):
        qs = qs.filter(entry_type=request.GET['type'])
    query = (request.GET.get('q') or '').strip()
    if query:
        category = _obj(KnowledgeCategory, request.GET.get('category'))
        status = request.GET.get('status') or KnowledgeEntry.Status.PUBLISHED
        rows = services.search_ranked(
            query, category=category, include_archived=True, limit=500)
        rows = [row for row in rows if row['entry'].status == status]
        return _ranked_page(request, rows)
    return _paginate(request, qs.order_by('-updated_at', '-id'), EntryListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:manage')
def entry_create(request):
    serializer = EntryWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    category = None
    if data.get('category_id'):
        category = _obj(KnowledgeCategory, data['category_id'])
        if category is None:
            return Response({'error': '分类不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        entry = services.create_entry(
            title=data.get('title', ''), category=category,
            entry_type=data.get('entry_type', KnowledgeEntry.EntryType.ARTICLE),
            content=data.get('content', ''), tags=data.get('tags', ''),
            source_url=data.get('source_url', ''), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(EntrySerializer(entry).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:view')
def entry_search(request):
    category = None
    if request.GET.get('category'):
        category = _obj(KnowledgeCategory, request.GET['category'])
    query = (request.GET.get('q') or '').strip()
    include_archived = request.GET.get('archived') in ('1', 'true')
    if query:
        rows = services.search_ranked(
            query, category=category, include_archived=include_archived, limit=500,
        )
        return _ranked_page(request, rows)
    qs = services.search_entries(
        '', category=category, include_archived=include_archived)
    return _paginate(request, qs, EntryListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:manage')
def entry_reindex(request):
    count = services.rebuild_all_indexes()
    return Response({'ok': True, 'entries': count})


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:view')
def entry_detail(request, pk):
    entry = KnowledgeEntry.objects.select_related('category').filter(pk=pk).first()
    if entry is None:
        return Response({'error': '知识条目不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        services.record_view(entry)
        return Response(EntrySerializer(entry).data)
    if not _has(request, 'knowledge:entry:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        services.delete_entry(entry)
        return Response({'ok': True})
    serializer = EntryWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'category_id' in data:
        category_id = data.pop('category_id')
        category = _obj(KnowledgeCategory, category_id) if category_id else None
        if category_id and category is None:
            return Response({'error': '分类不存在'}, status=status.HTTP_404_NOT_FOUND)
        data['category'] = category
    try:
        services.update_entry(entry, **data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(EntrySerializer(entry).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:publish')
def entry_publish(request, pk):
    entry = KnowledgeEntry.objects.filter(pk=pk).first()
    if entry is None:
        return Response({'error': '知识条目不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.publish_entry(entry)
    return Response(EntrySerializer(entry).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:publish')
def entry_archive(request, pk):
    entry = KnowledgeEntry.objects.filter(pk=pk).first()
    if entry is None:
        return Response({'error': '知识条目不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.archive_entry(entry)
    return Response(EntrySerializer(entry).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:view')
def entry_comments(request, pk):
    entry = KnowledgeEntry.objects.filter(pk=pk).first()
    if entry is None:
        return Response({'error': '知识条目不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'POST':
        serializer = CommentWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            comment = services.add_comment(
                entry, serializer.validated_data['body'],
                is_internal=serializer.validated_data.get('is_internal', False),
                operator=request.user,
            )
        except ValueError as exc:
            return _action_error(exc)
        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)
    qs = entry.comments.all()
    if not _has(request, 'knowledge:entry:manage'):
        qs = qs.filter(is_internal=False)
    return Response(CommentSerializer(qs, many=True).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:manage')
def comment_delete(request, pk):
    comment = KnowledgeComment.objects.filter(pk=pk).first()
    if comment is None:
        return Response({'error': '评论不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_comment(comment)
    return Response({'ok': True})


# ---------------------------------------------------------------------------
# 同义词 / 停用词 / 统计
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:config:view')
def synonym_list(request):
    if request.method == 'POST':
        if not _has(request, 'knowledge:config:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        serializer = SynonymWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            row = services.save_synonym(
                term=serializer.validated_data['term'],
                synonyms=serializer.validated_data['synonyms'],
            )
        except ValueError as exc:
            return _action_error(exc)
        return Response(SynonymSerializer(row).data, status=status.HTTP_201_CREATED)
    return _paginate(request, Synonym.objects.order_by('term'), SynonymSerializer)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:config:manage')
def synonym_delete(request, pk):
    row = Synonym.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': '同义词不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_synonym(row)
    return Response({'ok': True})


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:config:view')
def stopword_list(request):
    if request.method == 'POST':
        if not _has(request, 'knowledge:config:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        serializer = StopWordWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            row = services.save_stopword(serializer.validated_data['word'])
        except ValueError as exc:
            return _action_error(exc)
        return Response(StopWordSerializer(row).data, status=status.HTTP_201_CREATED)
    return _paginate(request, StopWord.objects.order_by('word'), StopWordSerializer)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:config:manage')
def stopword_delete(request, pk):
    row = StopWord.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': '停用词不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_stopword(row)
    return Response({'ok': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('knowledge:entry:view')
def knowledge_stats(request):
    return Response(services.knowledge_stats())
