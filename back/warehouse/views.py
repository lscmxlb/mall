from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from roles.services import user_org_id

from .models import Locator, Lot, StockMovement, Warehouse, WarehouseGoods
from .serializers import StockMovementSerializer, WarehouseSerializer, WarehouseGoodsSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_list(request):
    """仓库列表"""
    qs = Warehouse.objects.for_user(request.user)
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
        serializer.save(org_id=user_org_id(request.user))
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_update(request, pk):
    """更新仓库"""
    try:
        warehouse = Warehouse.objects.for_user(request.user).get(id=pk)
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
    qs = WarehouseGoods.objects.for_user(request.user).select_related('warehouse', 'product', 'sku')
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
    """更新仓库商品（仅 min_quantity/location；数量与锁定为流水缓存，禁直改）"""
    try:
        wg = WarehouseGoods.objects.for_user(request.user).get(id=pk)
    except WarehouseGoods.DoesNotExist:
        return Response({'error': '记录不存在'}, status=404)
    if 'quantity' in request.data or 'locked_quantity' in request.data:
        return Response({'error': '数量/锁定字段禁直改，请使用调整接口 goods/<id>/adjust/'}, status=400)
    serializer = WarehouseGoodsSerializer(wg, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_adjust(request):
    """库存手动调整：sku_id + warehouse_id + change_quantity（增量，可为负），经流水写入口落账。"""
    from products.models import Sku
    from .services import record_movement, stock_summary

    sku = Sku.objects.filter(id=request.data.get('sku_id')).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=404)
    warehouse = Warehouse.objects.for_user(request.user).filter(id=request.data.get('warehouse_id')).first()
    if warehouse is None:
        return Response({'error': '仓库不存在'}, status=404)

    try:
        change_quantity = int(request.data.get('change_quantity'))
    except (TypeError, ValueError):
        return Response({'error': 'change_quantity 必须为整数'}, status=400)
    if change_quantity == 0:
        return Response({'error': 'change_quantity 不能为 0'}, status=400)

    locator = None
    locator_id = request.data.get('locator_id')
    if locator_id:
        locator = Locator.objects.filter(id=locator_id, warehouse=warehouse).first()
        if locator is None:
            return Response({'error': '库位不存在或不属于该仓库'}, status=404)
    lot = None
    lot_id = request.data.get('lot_id')
    if lot_id:
        lot = Lot.objects.filter(id=lot_id, sku=sku).first()
        if lot is None:
            return Response({'error': '批次不存在或不属于该 SKU'}, status=404)

    try:
        movement = record_movement(
            sku=sku, warehouse=warehouse, biz_type='adjust',
            quantity=change_quantity, operator=request.user,
            remark=request.data.get('remark', ''),
            locator=locator, lot=lot,
        )
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    quantity, locked = stock_summary(sku, warehouse)
    return Response({
        'movement_id': movement.id,
        'quantity': quantity,
        'locked_quantity': locked,
        'change_quantity': change_quantity,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def stock_movement_list(request):
    """库存流水列表（按 SKU/商品/仓库/业务类型/来源单据筛选）"""
    qs = StockMovement.objects.for_user(request.user).select_related('sku', 'sku__product', 'warehouse')
    sku_id = request.GET.get('sku_id')
    product_id = request.GET.get('product_id')
    warehouse_id = request.GET.get('warehouse_id')
    biz_type = request.GET.get('biz_type')
    biz_ref = request.GET.get('biz_ref')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    if product_id:
        qs = qs.filter(sku__product_id=product_id)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if biz_type:
        qs = qs.filter(biz_type=biz_type)
    if biz_ref:
        qs = qs.filter(biz_ref=biz_ref)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = StockMovementSerializer(qs[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})
