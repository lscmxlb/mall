from decimal import Decimal

from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from products.models import Sku
from roles.permissions import require_permission

from . import services
from .models import Bom
from .serializers import BomListSerializer, BomSerializer, BomWriteSerializer


def _get_bom(pk):
    return Bom.objects.filter(pk=pk).first()


def _resolve_items(validated_items):
    """把 [{'sku_id','quantity','loss_rate'}] 解析为服务层入参 [{sku, quantity, loss_rate}]。"""
    sku_ids = [entry['sku_id'] for entry in validated_items]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids)}
    items = []
    for entry in validated_items:
        sku = skus.get(entry['sku_id'])
        if sku is None:
            return None, Response({'error': f'SKU 不存在：{entry["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST)
        items.append({
            'sku': sku,
            'quantity': entry['quantity'],
            'loss_rate': entry.get('loss_rate') or 0,
        })
    return items, None


def _jsonable(value):
    """Decimal → 字符串（JSON 输出保精度）。"""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_list(request):
    """BOM 列表：sku_id / status / q（编号、SKU 编码、商品标题）筛选。"""
    qs = Bom.objects.select_related('sku__product', 'created_by').prefetch_related('items')
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    bom_status = request.GET.get('status')
    if bom_status:
        qs = qs.filter(status=bom_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(sku__code__icontains=q) | Q(sku__product__title__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = BomListSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:create')
def bom_create(request):
    """创建 BOM（草稿，D20 取号，版本按 SKU 自增）。"""
    serializer = BomWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    if 'sku_id' not in data:
        return Response({'error': '必须指定目标 SKU'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.filter(pk=data['sku_id']).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)

    items, error = _resolve_items(data.get('items', []))
    if error:
        return error

    try:
        bom = services.create_bom(
            sku=sku, items=items, operator=request.user, remark=data.get('remark', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_detail(request, pk):
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(BomSerializer(bom).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:update')
def bom_update(request, pk):
    """编辑 BOM（仅草稿）。items 提供时整体替换。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = BomWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    items = None
    if 'items' in data:
        items, error = _resolve_items(data['items'])
        if error:
            return error

    try:
        bom = services.update_bom(bom, items=items, remark=data.get('remark'))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:activate')
def bom_activate(request, pk):
    """启用 BOM 版本（同 SKU 旧启用版本自动归档）。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        bom = services.activate_bom(bom, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:delete')
def bom_delete(request, pk):
    """删除 BOM（仅草稿）。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_bom(bom)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_requirements(request):
    """需求展开预览：sku_id + quantity → 分层需求树 + 外购件汇总。"""
    sku_id = request.GET.get('sku_id')
    quantity = request.GET.get('quantity')
    if not sku_id or quantity in (None, ''):
        return Response({'error': '必须提供 sku_id 与 quantity'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.filter(pk=sku_id).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = services.requirement_plan(sku, quantity)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(_jsonable(plan))
