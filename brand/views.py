from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import BrandCategory, Brand
from .serializers import BrandCategorySerializer, BrandSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def brand_category_list(request):
    """品牌分类列表"""
    qs = BrandCategory.objects.all()
    name = request.GET.get('name')
    if name:
        qs = qs.filter(name__icontains=name)
    serializer = BrandCategorySerializer(qs.order_by('sort_order', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def brand_category_create(request):
    """创建品牌分类"""
    serializer = BrandCategorySerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def brand_list(request):
    """品牌列表"""
    qs = Brand.objects.filter(is_active=True)
    name = request.GET.get('name')
    category_id = request.GET.get('category_id')
    if name:
        qs = qs.filter(name__icontains=name)
    if category_id:
        qs = qs.filter(category_id=category_id)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = BrandSerializer(qs.order_by('sort_order', 'id')[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def brand_create(request):
    """创建品牌"""
    serializer = BrandSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def brand_update(request, pk):
    """更新品牌"""
    try:
        brand = Brand.objects.get(id=pk)
    except Brand.DoesNotExist:
        return Response({'error': '品牌不存在'}, status=404)
    serializer = BrandSerializer(brand, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def brand_delete(request, pk):
    """删除品牌"""
    try:
        brand = Brand.objects.get(id=pk)
    except Brand.DoesNotExist:
        return Response({'error': '品牌不存在'}, status=404)
    brand.delete()
    return Response({'message': '品牌已删除'})
