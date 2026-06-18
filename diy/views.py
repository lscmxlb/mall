from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import DiyPage
from .serializers import DiyPageSerializer


@api_view(['GET'])
@permission_classes([AllowAny])
def diy_page_list_public(request):
    """前台 - 获取已发布的DIY页面列表"""
    pages = DiyPage.objects.filter(status='published').order_by('sort_order')
    serializer = DiyPageSerializer(pages, many=True)
    return Response({'count': pages.count(), 'results': serializer.data})


@api_view(['GET'])
@permission_classes([AllowAny])
def diy_page_detail_public(request, page_code):
    """前台 - 获取指定DIY页面详情"""
    try:
        page = DiyPage.objects.get(page_code=page_code, status='published')
        return Response(DiyPageSerializer(page).data)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=404)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def diy_page_list(request):
    """后台 - DIY页面列表"""
    pages = DiyPage.objects.all()
    serializer = DiyPageSerializer(pages, many=True)
    return Response({'count': pages.count(), 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def diy_page_create(request):
    """后台 - 创建DIY页面"""
    serializer = DiyPageSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def diy_page_update(request, pk):
    """后台 - 更新DIY页面"""
    try:
        page = DiyPage.objects.get(pk=pk)
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=404)
    serializer = DiyPageSerializer(page, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def diy_page_delete(request, pk):
    """后台 - 删除DIY页面"""
    try:
        page = DiyPage.objects.get(pk=pk)
        page.delete()
        return Response({'message': '删除成功'})
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=404)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def diy_page_publish(request, pk):
    """后台 - 发布DIY页面"""
    try:
        page = DiyPage.objects.get(pk=pk)
        page.status = 'published'
        page.publish_at = timezone.now()
        page.save()
        return Response({'message': '发布成功', 'publish_at': page.publish_at})
    except DiyPage.DoesNotExist:
        return Response({'error': '页面不存在'}, status=404)
