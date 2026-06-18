from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import F
from django.utils import timezone
from .models import SearchHistory, GoodsBrowse, Message
from .serializers import SearchHistorySerializer, GoodsBrowseSerializer, MessageSerializer


# === Search History ===

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def search_record(request):
    """记录搜索关键词"""
    keyword = request.data.get('keyword', '').strip()
    if not keyword:
        return Response({'error': '关键词不能为空'}, status=400)
    qs = SearchHistory.objects.filter(user=request.user, keyword=keyword)
    if qs.exists():
        qs.update(search_count=F('search_count') + 1, updated_at=timezone.now())
    else:
        SearchHistory.objects.create(user=request.user, keyword=keyword)
    return Response({'message': '搜索已记录'})

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def search_history_list(request):
    """当前用户搜索历史"""
    qs = SearchHistory.objects.filter(user=request.user).order_by('-updated_at')[:50]
    data = []
    for h in qs:
        data.append({
            'keyword': h.keyword,
            'search_count': h.search_count,
            'updated_at': h.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'results': data})


@api_view(['DELETE', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def search_history_clear(request):
    """清空搜索历史"""
    SearchHistory.objects.filter(user=request.user).delete()
    return Response({'message': '搜索历史已清空'})


@api_view(['GET'])
@permission_classes([])
def hot_search_list(request):
    """热门搜索排行（聚合搜索频率）"""
    from django.db.models import Sum
    limit = int(request.GET.get('limit', 10))
    qs = SearchHistory.objects.values('keyword').annotate(total=Sum('search_count')).order_by('-total')[:limit]
    return Response({'results': list(qs)})


# === Goods Browse ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def browse_history_list(request):
    """当前用户浏览历史"""
    qs = GoodsBrowse.objects.filter(user=request.user).select_related('product')[:100]
    serializer = GoodsBrowseSerializer(qs, many=True)
    return Response({'results': serializer.data})


@api_view(['DELETE', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def browse_history_clear(request):
    """清空浏览历史"""
    GoodsBrowse.objects.filter(user=request.user).delete()
    return Response({'message': '浏览历史已清空'})


# === Message ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def message_list(request):
    """当前用户消息列表"""
    qs = request.user.messages.all()
    msg_type = request.GET.get('type')
    if msg_type:
        qs = qs.filter(type=msg_type)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    unread = request.user.messages.filter(is_read=False).count()
    serializer = MessageSerializer(qs.order_by('-created_at')[start:end], many=True)
    return Response({
        'count': total,
        'unread': unread,
        'page': page,
        'page_size': page_size,
        'results': serializer.data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def message_detail(request, pk):
    """消息详情（自动标记已读）"""
    try:
        msg = Message.objects.get(id=pk, user=request.user)
    except Message.DoesNotExist:
        return Response({'error': '消息不存在'}, status=404)
    if not msg.is_read:
        msg.is_read = True
        msg.read_at = timezone.now()
        msg.save(update_fields=['is_read', 'read_at'])
    serializer = MessageSerializer(msg)
    return Response(serializer.data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def message_mark_read(request):
    """批量标记已读"""
    message_ids = request.data.get('message_ids', [])
    if not message_ids:
        return Response({'error': '请指定消息ID'}, status=400)
    Message.objects.filter(
        id__in=message_ids, user=request.user, is_read=False
    ).update(is_read=True, read_at=timezone.now())
    return Response({'message': '已标记为已读'})


@api_view(['DELETE', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def message_clear(request):
    """清空消息"""
    Message.objects.filter(user=request.user).delete()
    return Response({'message': '消息已清空'})
