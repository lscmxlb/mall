from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from roles.permissions import require_permission

from .components import enrich_components, normalize_components
from .models import DiyPage
from .serializers import DiyPageSerializer


def _summary(page):
    return {
        'id': page.id,
        'name': page.name,
        'page_code': page.page_code,
        'page_type': page.page_type,
        'page_type_display': page.get_page_type_display(),
        'preview_image': page.preview_image,
        'status': page.status,
        'publish_at': page.publish_at,
        'updated_at': page.updated_at,
    }


# --- Public APIs ---

@api_view(['GET'])
@permission_classes([AllowAny])
def diy_page_list_public(request):
    pages = DiyPage.objects.filter(status='published').order_by('sort_order', '-publish_at')
    return Response({'count': pages.count(), 'results': [_summary(page) for page in pages]})


@api_view(['GET'])
@permission_classes([AllowAny])
def diy_page_detail_public(request, page_code):
    try:
        page = DiyPage.objects.get(page_code=page_code, status='published')
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在或未发布'}, status=status.HTTP_404_NOT_FOUND)
    components = page.published_components or page.components
    return Response({
        'id': page.id,
        'name': page.name,
        'page_code': page.page_code,
        'page_type': page.page_type,
        'preview_image': page.preview_image,
        'publish_at': page.publish_at,
        'components': enrich_components(components),
    })


# --- Admin APIs ---

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:view')
def diy_page_list(request):
    pages = DiyPage.objects.all().order_by('sort_order', '-created_at')
    data = []
    for page in pages:
        item = _summary(page)
        item['component_count'] = len(page.components or [])
        item['published_component_count'] = len(page.published_components or [])
        data.append(item)
    return Response({'count': len(data), 'results': data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:view')
def diy_page_detail(request, pk):
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(DiyPageSerializer(page).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:create')
def diy_page_create(request):
    serializer = DiyPageSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    page = serializer.save()
    return Response(DiyPageSerializer(page).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:update')
def diy_page_update(request, pk):
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = DiyPageSerializer(page, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(DiyPageSerializer(page).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:delete')
def diy_page_delete(request, pk):
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=status.HTTP_404_NOT_FOUND)
    page.delete()
    return Response({'message': '删除成功'})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:publish')
def diy_page_publish(request, pk):
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        components = normalize_components(page.components)
    except Exception as exc:
        return Response({'error': f'页面组件校验失败：{exc}'}, status=status.HTTP_400_BAD_REQUEST)
    if not components:
        return Response({'error': '页面至少需要一个区块才能发布'}, status=status.HTTP_400_BAD_REQUEST)
    page.components = components
    page.published_components = components
    page.status = 'published'
    page.publish_at = timezone.now()
    page.save()
    return Response({'message': '发布成功', 'publish_at': page.publish_at})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:diy_page:publish')
def diy_page_offline(request, pk):
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=status.HTTP_404_NOT_FOUND)
    page.status = 'offline'
    page.save()
    return Response({'message': '已下线', 'status': page.status})
