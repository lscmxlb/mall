from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import Slide, Navigation, QuickNav
from .serializers import SlideSerializer, NavigationSerializer, QuickNavSerializer


# === Slide ===

@api_view(['GET'])
@permission_classes([AllowAny])
def slide_list(request):
    """轮播图列表（公开，仅启用且有效期内）"""
    now = timezone.now()
    qs = Slide.objects.filter(is_active=True)
    position = request.GET.get('position')
    if position:
        qs = qs.filter(position=position)
    qs = qs.exclude(start_at__gt=now).exclude(end_at__lt=now)
    serializer = SlideSerializer(qs, many=True)
    return Response({'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def slide_list_admin(request):
    """轮播图管理列表"""
    qs = Slide.objects.all()
    serializer = SlideSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def slide_create(request):
    """创建轮播图"""
    serializer = SlideSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def slide_update(request, pk):
    """更新轮播图"""
    try:
        slide = Slide.objects.get(id=pk)
    except Slide.DoesNotExist:
        return Response({'error': '轮播图不存在'}, status=404)
    serializer = SlideSerializer(slide, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def slide_delete(request, pk):
    """删除轮播图"""
    try:
        slide = Slide.objects.get(id=pk)
    except Slide.DoesNotExist:
        return Response({'error': '轮播图不存在'}, status=404)
    slide.delete()
    return Response({'message': '轮播图已删除'})


# === Navigation ===

@api_view(['GET'])
@permission_classes([AllowAny])
def navigation_list(request):
    """导航菜单列表"""
    position = request.GET.get('position', 'header')
    qs = Navigation.objects.filter(is_active=True, parent__isnull=True, position=position)
    serializer = NavigationSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def navigation_list_admin(request):
    """导航管理列表"""
    qs = Navigation.objects.all()
    serializer = NavigationSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def navigation_create(request):
    """创建导航"""
    serializer = NavigationSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def navigation_update(request, pk):
    """更新导航"""
    try:
        nav = Navigation.objects.get(id=pk)
    except Navigation.DoesNotExist:
        return Response({'error': '导航不存在'}, status=404)
    serializer = NavigationSerializer(nav, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def navigation_delete(request, pk):
    """删除导航"""
    try:
        nav = Navigation.objects.get(id=pk)
    except Navigation.DoesNotExist:
        return Response({'error': '导航不存在'}, status=404)
    nav.delete()
    return Response({'message': '导航已删除'})


# === QuickNav ===

@api_view(['GET'])
@permission_classes([AllowAny])
def quick_nav_list(request):
    """快捷菜单列表"""
    now = timezone.now()
    qs = QuickNav.objects.filter(is_active=True)
    qs = qs.exclude(start_at__gt=now).exclude(end_at__lt=now)
    serializer = QuickNavSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def quick_nav_create(request):
    """创建快捷菜单"""
    serializer = QuickNavSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def quick_nav_update(request, pk):
    """更新快捷菜单"""
    try:
        qn = QuickNav.objects.get(id=pk)
    except QuickNav.DoesNotExist:
        return Response({'error': '快捷菜单不存在'}, status=404)
    serializer = QuickNavSerializer(qn, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def quick_nav_delete(request, pk):
    """删除快捷菜单"""
    try:
        qn = QuickNav.objects.get(id=pk)
    except QuickNav.DoesNotExist:
        return Response({'error': '快捷菜单不存在'}, status=404)
    qn.delete()
    return Response({'message': '快捷菜单已删除'})
