from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import get_user_model
from django.db.models import Sum

User = get_user_model()


def _get_user_integral(user):
    """计算用户积分余额"""
    total = user.integral_logs.aggregate(total=Sum('amount'))['total'] or 0
    locked = user.integral_logs.aggregate(locked=Sum('locked'))['locked'] or 0
    return total, locked


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def integral_balance(request):
    """当前用户积分余额"""
    total, locked = _get_user_integral(request.user)
    return Response({'total': total, 'locked': locked})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def integral_log_list(request):
    """当前用户积分日志"""
    qs = request.user.integral_logs.all()
    log_type = request.GET.get('type')
    if log_type:
        qs = qs.filter(type=log_type)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    logs = []
    for log in qs.order_by('-created_at')[start:end]:
        logs.append({
            'id': log.id,
            'type': log.type,
            'type_display': log.get_type_display(),
            'source': log.source,
            'source_display': log.get_source_display(),
            'amount': log.amount,
            'balance': log.balance,
            'reason': log.reason,
            'created_at': log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': logs})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def address_list(request):
    """当前用户地址列表"""
    qs = request.user.addresses.filter(is_active=True)
    from users.models_p1 import UserAddress
    serializer_data = []
    for addr in qs:
        serializer_data.append({
            'id': addr.id,
            'name': addr.name,
            'phone': addr.phone,
            'province': addr.province,
            'city': addr.city,
            'district': addr.district,
            'detail': addr.detail,
            'postal_code': addr.postal_code,
            'is_default': addr.is_default,
        })
    return Response({'results': serializer_data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def address_create(request):
    """创建地址"""
    from users.models_p1 import UserAddress
    data = request.data
    if not all(k in data for k in ('name', 'phone', 'province', 'city', 'district', 'detail')):
        return Response({'error': '缺少必填字段'}, status=400)
    addr = UserAddress.objects.create(
        user=request.user,
        name=data['name'],
        phone=data['phone'],
        province=data['province'],
        city=data['city'],
        district=data['district'],
        detail=data['detail'],
        postal_code=data.get('postal_code', ''),
        is_default=data.get('is_default', False),
    )
    return Response({
        'id': addr.id,
        'name': addr.name,
        'phone': addr.phone,
        'province': addr.province,
        'city': addr.city,
        'district': addr.district,
        'detail': addr.detail,
        'is_default': addr.is_default,
    }, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def address_update(request, pk):
    """更新地址"""
    from users.models_p1 import UserAddress
    try:
        addr = UserAddress.objects.get(id=pk, user=request.user)
    except UserAddress.DoesNotExist:
        return Response({'error': '地址不存在'}, status=404)
    for field in ('name', 'phone', 'province', 'city', 'district', 'detail', 'postal_code', 'is_default'):
        if field in request.data:
            setattr(addr, field, request.data[field])
    addr.save()
    return Response({'message': '地址已更新', 'is_default': addr.is_default})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def address_delete(request, pk):
    """删除地址"""
    from users.models_p1 import UserAddress
    try:
        addr = UserAddress.objects.get(id=pk, user=request.user)
    except UserAddress.DoesNotExist:
        return Response({'error': '地址不存在'}, status=404)
    addr.is_active = False
    addr.save()
    return Response({'message': '地址已删除'})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def platform_list(request):
    """当前用户平台绑定列表"""
    from users.models_p1 import UserPlatform
    qs = request.user.platforms.all()
    data = []
    for p in qs:
        data.append({
            'id': p.id,
            'platform': p.platform,
            'platform_display': p.get_platform_display(),
            'nickname': p.nickname,
            'avatar': p.avatar,
            'is_bound': p.is_bound,
            'bound_at': p.bound_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def platform_unbind(request):
    """解绑平台"""
    from users.models_p1 import UserPlatform
    platform = request.data.get('platform')
    if not platform:
        return Response({'error': '请指定平台'}, status=400)
    try:
        p = UserPlatform.objects.get(user=request.user, platform=platform, is_bound=True)
    except UserPlatform.DoesNotExist:
        return Response({'error': '未绑定该平台'}, status=404)
    p.is_bound = False
    from django.utils import timezone
    p.unbound_at = timezone.now()
    p.save()
    return Response({'message': f'{p.get_platform_display()}已解绑'})
