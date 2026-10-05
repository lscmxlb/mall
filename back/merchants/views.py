"""入驻商档案 API（D8）：CRUD + 状态机 + 商品归属分配（D14 三段式权限键）。"""
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from .models import Merchant
from .serializers import (
    MerchantAccountSerializer,
    MerchantCreateSerializer,
    MerchantDetailSerializer,
    MerchantListSerializer,
)
from .services import MerchantError, assign_listing_merchant


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:view')
def merchant_list(request):
    """入驻商列表：status / search（编码、名称、联系人、电话）筛选 + 分页。"""
    qs = Merchant.objects.select_related('logo').all()
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    search = request.GET.get('search')
    if search:
        qs = qs.filter(
            Q(code__icontains=search) | Q(name__icontains=search)
            | Q(contact_name__icontains=search) | Q(phone__icontains=search)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': MerchantListSerializer(qs[start:start + page_size], many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:view')
def merchant_detail(request, pk):
    merchant = Merchant.objects.filter(pk=pk).first()
    if merchant is None:
        return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(MerchantDetailSerializer(merchant).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:create')
def merchant_create(request):
    serializer = MerchantCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        merchant = serializer.save()
    except MerchantError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(MerchantDetailSerializer(merchant).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:update')
def merchant_update(request, pk):
    merchant = Merchant.objects.filter(pk=pk).first()
    if merchant is None:
        return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = MerchantDetailSerializer(
        merchant, data=request.data, partial=True,
    )
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:delete')
def merchant_delete(request, pk):
    from .services import MerchantError, delete_merchant

    merchant = Merchant.objects.filter(pk=pk).first()
    if merchant is None:
        return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        delete_merchant(merchant)
    except MerchantError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '入驻商已删除'})


def _run_transition(request, pk, handler):
    merchant = Merchant.objects.filter(pk=pk).first()
    if merchant is None:
        return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        merchant = handler(merchant, user=request.user, comment=request.data.get('comment', ''))
    except MerchantError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(MerchantDetailSerializer(merchant).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:approve')
def merchant_approve(request, pk):
    from .services import approve_merchant
    return _run_transition(request, pk, approve_merchant)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:reject')
def merchant_reject(request, pk):
    from .services import reject_merchant
    return _run_transition(request, pk, reject_merchant)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:suspend')
def merchant_suspend(request, pk):
    from .services import suspend_merchant
    return _run_transition(request, pk, suspend_merchant)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:resume')
def merchant_resume(request, pk):
    from .services import resume_merchant
    return _run_transition(request, pk, resume_merchant)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:account')
def merchant_account(request, pk):
    """开通/重置入驻商主理人账号（P4-5）：建档用户 + 绑定 merchant_owner 角色。"""
    from .services import bind_merchant_account

    merchant = Merchant.objects.filter(pk=pk).first()
    if merchant is None:
        return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = MerchantAccountSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        owner, created = bind_merchant_account(merchant, **serializer.validated_data)
    except MerchantError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        {
            'message': '账号已开通' if created else '账号信息已更新',
            'username': owner.username,
            'user_id': owner.pk,
            'created': created,
        },
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('mall:merchant:update')
def merchant_assign_products(request):
    """批量分配商品归属：body {product_ids: [...], merchant_id: <id|null>}（null=自营）。"""
    from products.models import Product

    product_ids = request.data.get('product_ids') or []
    if not isinstance(product_ids, list) or not product_ids:
        return Response({'error': '请提供 product_ids'}, status=status.HTTP_400_BAD_REQUEST)

    merchant = None
    merchant_id = request.data.get('merchant_id')
    if merchant_id:
        merchant = Merchant.objects.filter(pk=merchant_id).first()
        if merchant is None:
            return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
        if merchant.status != 'approved':
            return Response(
                {'error': '仅已通过的入驻商可接收商品归属'},
                status=status.HTTP_400_BAD_REQUEST,
            )

    products = list(Product.objects.filter(id__in=product_ids))
    if len(products) != len(set(product_ids)):
        return Response({'error': '部分商品不存在'}, status=status.HTTP_400_BAD_REQUEST)

    changed = assign_listing_merchant(products, merchant)
    return Response({
        'message': f'已更新 {changed} 个商品的归属',
        'changed': changed,
        'merchant_id': merchant.pk if merchant else None,
    })
