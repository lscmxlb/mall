from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import GoodsSpecType, GoodsSpecValue, GoodsSpecBase, Product


# === Goods Spec Type ===

@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def spec_type_list(request, product_id):
    """商品规格类型列表"""
    qs = GoodsSpecType.objects.filter(product_id=product_id).prefetch_related('values')
    data = []
    for st in qs:
        data.append({
            'id': st.id,
            'name': st.name,
            'sort_order': st.sort_order,
            'values': [{'id': v.id, 'name': v.name, 'sort_order': v.sort_order} for v in st.values.all()],
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_type_create(request, product_id):
    """创建商品规格类型"""
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '商品不存在'}, status=404)
    name = request.data.get('name')
    if not name:
        return Response({'error': '规格名称不能为空'}, status=400)
    st = GoodsSpecType.objects.create(product=product, name=name, sort_order=request.data.get('sort_order', 0))
    # 批量创建规格值
    values = request.data.get('values', [])
    if isinstance(values, list):
        for i, v in enumerate(values):
            GoodsSpecValue.objects.create(spec_type=st, name=v, sort_order=i)
    return Response({'message': '规格类型已创建', 'id': st.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_type_delete(request, pk):
    """删除规格类型（同时删除所有规格值和关联SKU）"""
    try:
        st = GoodsSpecType.objects.get(id=pk)
    except GoodsSpecType.DoesNotExist:
        return Response({'error': '规格类型不存在'}, status=404)
    st.delete()
    return Response({'message': '规格类型已删除'})


# === Goods Spec Value ===

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_value_create(request, spec_type_id):
    """创建规格值"""
    try:
        st = GoodsSpecType.objects.get(id=spec_type_id)
    except GoodsSpecType.DoesNotExist:
        return Response({'error': '规格类型不存在'}, status=404)
    name = request.data.get('name')
    if not name:
        return Response({'error': '规格值不能为空'}, status=400)
    sv = GoodsSpecValue.objects.create(spec_type=st, name=name, sort_order=request.data.get('sort_order', 0))
    return Response({'message': '规格值已创建', 'id': sv.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_value_delete(request, pk):
    """删除规格值"""
    try:
        sv = GoodsSpecValue.objects.get(id=pk)
    except GoodsSpecValue.DoesNotExist:
        return Response({'error': '规格值不存在'}, status=404)
    sv.delete()
    return Response({'message': '规格值已删除'})


# === Goods Spec Base (SKU) ===

@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def sku_list(request, product_id):
    """商品SKU列表"""
    qs = GoodsSpecBase.objects.filter(product_id=product_id).prefetch_related('specs')
    data = []
    for sku in qs:
        spec_names = ' / '.join([v.name for v in sku.specs.all()])
        data.append({
            'id': sku.id,
            'coding': sku.coding,
            'price': str(sku.price),
            'original_price': str(sku.original_price) if sku.original_price else None,
            'inventory': sku.inventory,
            'weight': str(sku.weight) if sku.weight else None,
            'barcode': sku.barcode,
            'specs': [{'id': v.id, 'name': v.name} for v in sku.specs.all()],
            'spec_display': spec_names,
            'is_active': sku.is_active,
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def sku_save(request, product_id):
    """保存/更新SKU"""
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '商品不存在'}, status=404)
    data = request.data
    if not data.get('price'):
        return Response({'error': '价格不能为空'}, status=400)
    spec_ids = data.get('spec_ids', [])
    sku_id = data.get('id')
    if sku_id:
        try:
            sku = GoodsSpecBase.objects.get(id=sku_id, product=product)
        except GoodsSpecBase.DoesNotExist:
            return Response({'error': 'SKU不存在'}, status=404)
        sku.price = data['price']
        sku.original_price = data.get('original_price')
        sku.inventory = data.get('inventory', 0)
        sku.weight = data.get('weight')
        sku.barcode = data.get('barcode', '')
        sku.coding = data.get('coding', '')
        sku.is_active = data.get('is_active', True)
        sku.save()
        if spec_ids:
            sku.specs.set(spec_ids)
        return Response({'message': 'SKU已更新', 'id': sku.id})
    else:
        sku = GoodsSpecBase.objects.create(
            product=product,
            coding=data.get('coding', ''),
            price=data['price'],
            original_price=data.get('original_price'),
            inventory=data.get('inventory', 0),
            weight=data.get('weight'),
            barcode=data.get('barcode', ''),
            is_active=data.get('is_active', True),
        )
        if spec_ids:
            sku.specs.set(spec_ids)
        return Response({'message': 'SKU已创建', 'id': sku.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def sku_delete(request, pk):
    """删除SKU"""
    try:
        sku = GoodsSpecBase.objects.get(id=pk)
    except GoodsSpecBase.DoesNotExist:
        return Response({'error': 'SKU不存在'}, status=404)
    sku.delete()
    return Response({'message': 'SKU已删除'})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def sku_inventory_update(request, pk):
    """更新SKU库存"""
    try:
        sku = GoodsSpecBase.objects.get(id=pk)
    except GoodsSpecBase.DoesNotExist:
        return Response({'error': 'SKU不存在'}, status=404)
    delta = request.data.get('delta')  # 正数增加，负数减少
    if delta is not None:
        new_inv = sku.inventory + int(delta)
        sku.inventory = max(0, new_inv)
    else:
        sku.inventory = int(request.data.get('inventory', sku.inventory))
    sku.save()
    return Response({'message': '库存已更新', 'inventory': sku.inventory})
