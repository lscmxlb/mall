from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from .models import Warehouse, WarehouseGoods
from .serializers import WarehouseSerializer, WarehouseGoodsSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_list(request):
    """仓库列表"""
    qs = Warehouse.objects.all()
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    serializer = WarehouseSerializer(qs.order_by('-is_default', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_create(request):
    """创建仓库"""
    serializer = WarehouseSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_update(request, pk):
    """更新仓库"""
    try:
        warehouse = Warehouse.objects.get(id=pk)
    except Warehouse.DoesNotExist:
        return Response({'error': '仓库不存在'}, status=404)
    serializer = WarehouseSerializer(warehouse, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_list(request):
    """仓库商品列表"""
    qs = WarehouseGoods.objects.select_related('warehouse', 'product', 'sku')
    warehouse_id = request.GET.get('warehouse_id')
    product_id = request.GET.get('product_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if product_id:
        qs = qs.filter(product_id=product_id)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = WarehouseGoodsSerializer(qs.order_by('id')[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_update(request, pk):
    """更新仓库商品库存"""
    try:
        wg = WarehouseGoods.objects.get(id=pk)
    except WarehouseGoods.DoesNotExist:
        return Response({'error': '记录不存在'}, status=404)
    old_qty = wg.quantity
    serializer = WarehouseGoodsSerializer(wg, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        change = wg.quantity - old_qty
        return Response({**serializer.data, 'change_quantity': change})
    return Response(serializer.errors, status=400)
