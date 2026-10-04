from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from .models import Express
from .serializers import ExpressSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def express_list(request):
    """快递公司列表"""
    qs = Express.objects.filter(is_active=True)
    serializer = ExpressSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def express_list_admin(request):
    """快递公司列表（管理员，含停用）"""
    qs = Express.objects.all()
    serializer = ExpressSerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def express_create(request):
    """创建快递公司"""
    serializer = ExpressSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def express_update(request, pk):
    """更新快递公司"""
    try:
        express = Express.objects.get(id=pk)
    except Express.DoesNotExist:
        return Response({'error': '快递公司不存在'}, status=404)
    serializer = ExpressSerializer(express, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def express_delete(request, pk):
    """删除快递公司"""
    try:
        express = Express.objects.get(id=pk)
    except Express.DoesNotExist:
        return Response({'error': '快递公司不存在'}, status=404)
    express.delete()
    return Response({'message': '快递公司已删除'})
