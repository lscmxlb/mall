from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import SpecTemplate, ParamsTemplate, GoodsFavor


# === Spec Template ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def spec_template_list(request):
    """规格模板列表"""
    qs = SpecTemplate.objects.filter(is_active=True)
    data = []
    for t in qs:
        data.append({
            'id': t.id,
            'name': t.name,
            'spec_type_name': t.spec_type_name,
            'spec_values': t.spec_values.split('\n'),
            'sort_order': t.sort_order,
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_template_create(request):
    """创建规格模板"""
    data = request.data
    if not all(k in data for k in ('name', 'spec_type_name', 'spec_values')):
        return Response({'error': '缺少必填字段'}, status=400)
    spec_values = data['spec_values']
    if isinstance(spec_values, list):
        spec_values = '\n'.join(spec_values)
    t = SpecTemplate.objects.create(
        name=data['name'],
        spec_type_name=data['spec_type_name'],
        spec_values=spec_values,
        sort_order=data.get('sort_order', 0),
    )
    return Response({'message': '规格模板已创建', 'id': t.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def spec_template_delete(request, pk):
    """删除规格模板"""
    try:
        t = SpecTemplate.objects.get(id=pk)
    except SpecTemplate.DoesNotExist:
        return Response({'error': '模板不存在'}, status=404)
    t.delete()
    return Response({'message': '规格模板已删除'})


# === Params Template ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def params_template_list(request):
    """参数模板列表"""
    qs = ParamsTemplate.objects.filter(is_active=True)
    data = []
    for t in qs:
        data.append({
            'id': t.id,
            'name': t.name,
            'params': t.params,
            'category_id': t.category_id,
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def params_template_create(request):
    """创建参数模板"""
    data = request.data
    if not all(k in data for k in ('name', 'params')):
        return Response({'error': '缺少必填字段'}, status=400)
    t = ParamsTemplate.objects.create(
        name=data['name'],
        params=data['params'],
        category_id=data.get('category_id'),
    )
    return Response({'message': '参数模板已创建', 'id': t.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def params_template_delete(request, pk):
    """删除参数模板"""
    try:
        t = ParamsTemplate.objects.get(id=pk)
    except ParamsTemplate.DoesNotExist:
        return Response({'error': '模板不存在'}, status=404)
    t.delete()
    return Response({'message': '参数模板已删除'})


# === Goods Favor ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def favor_list(request):
    """收藏列表"""
    qs = request.user.favors.select_related('product').all()
    data = []
    for f in qs:
        data.append({
            'id': f.id,
            'product_id': f.product.id,
            'product_name': f.product.title,
            'product_price': str(f.product.min_price),
            'product_image': f.product.featured_image.url if f.product.featured_image else '',
            'created_at': f.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def favor_toggle(request):
    """收藏/取消收藏"""
    product_id = request.data.get('product_id')
    if not product_id:
        return Response({'error': '请指定商品ID'}, status=400)
    try:
        favor = GoodsFavor.objects.get(user=request.user, product_id=product_id)
        favor.delete()
        return Response({'action': 'removed', 'message': '已取消收藏'})
    except GoodsFavor.DoesNotExist:
        from products.models import Product
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response({'error': '商品不存在'}, status=404)
        GoodsFavor.objects.create(user=request.user, product=product)
        return Response({'action': 'added', 'message': '已收藏'}, status=201)
