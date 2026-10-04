from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import Store
from .serializers import StoreSerializer


@api_view(['GET'])
def store_list(request):
    """门店列表（公开）"""
    qs = Store.objects.filter(status='open')
    city = request.GET.get('city')
    if city:
        qs = qs.filter(city__icontains=city)
    serializer = StoreSerializer(qs.order_by('id'), many=True)
    return Response({'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_list_admin(request):
    """门店管理列表"""
    qs = Store.objects.all()
    serializer = StoreSerializer(qs.order_by('id'), many=True)
    return Response({'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_create(request):
    """创建门店"""
    serializer = StoreSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_update(request, pk):
    """更新门店"""
    try:
        store = Store.objects.get(id=pk)
    except Store.DoesNotExist:
        return Response({'error': '门店不存在'}, status=404)
    serializer = StoreSerializer(store, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_delete(request, pk):
    """删除门店"""
    try:
        store = Store.objects.get(id=pk)
    except Store.DoesNotExist:
        return Response({'error': '门店不存在'}, status=404)
    store.delete()
    return Response({'message': '门店已删除'})
