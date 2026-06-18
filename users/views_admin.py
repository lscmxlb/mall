from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
from django.contrib.auth import get_user_model
from django.db.models import Count

User = get_user_model()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_list(request):
    """管理员 - 用户列表"""
    qs = User.objects.all()

    search = request.GET.get('search')
    if search:
        qs = qs.filter(
            Q(username__icontains=search) |
            Q(name__icontains=search) |
            Q(email__icontains=search) |
            Q(phone__icontains=search)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    users = qs[start:end]

    data = []
    for u in users:
        data.append({
            'id': u.id,
            'username': u.username,
            'name': getattr(u, 'name', u.get_full_name()),
            'email': u.email,
            'phone': getattr(u, 'phone', ''),
            'nickname': getattr(u, 'nickname', ''),
            'gender': getattr(u, 'gender', ''),
            'city': getattr(u, 'city', ''),
            'address': getattr(u, 'address', ''),
            'is_active': u.is_active,
            'is_staff': u.is_staff,
            'is_superuser': u.is_superuser,
            'last_login': u.last_login.strftime('%Y-%m-%d %H:%M:%S') if u.last_login else None,
            'date_joined': u.date_joined.strftime('%Y-%m-%d %H:%M:%S'),
        })

    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_detail(request, pk):
    """管理员 - 用户详情"""
    try:
        user = User.objects.get(id=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=404)

    return Response({
        'id': user.id,
        'username': user.username,
        'name': user.name,
        'email': user.email,
        'phone': user.phone,
        'is_active': user.is_active,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'last_login': user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else None,
        'date_joined': user.date_joined.strftime('%Y-%m-%d %H:%M:%S'),
        'groups': [{'id': g.id, 'name': g.name} for g in user.groups.all()],
    })


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_update(request, pk):
    """管理员 - 更新用户信息"""
    try:
        user = User.objects.get(id=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=404)

    if 'name' in request.data:
        user.name = request.data['name']
    if 'email' in request.data:
        user.email = request.data['email']
    if 'phone' in request.data:
        user.phone = request.data['phone']
    if 'nickname' in request.data:
        user.nickname = request.data['nickname']
    if 'gender' in request.data:
        user.gender = request.data['gender']
    if 'city' in request.data:
        user.city = request.data['city']
    if 'address' in request.data:
        user.address = request.data['address']
    if 'is_staff' in request.data:
        user.is_staff = request.data['is_staff']

    user.save(update_fields=['name', 'email', 'phone', 'nickname', 'gender', 'city', 'address', 'is_staff'])

    return Response({'message': '用户信息已更新'})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_toggle_status(request, pk):
    """管理员 - 启用/禁用用户"""
    try:
        user = User.objects.get(id=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=404)

    if user == request.user:
        return Response({'error': '不能操作自己'}, status=400)

    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])

    return Response({
        'message': f'用户已{"启用" if user.is_active else "禁用"}',
        'is_active': user.is_active,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_dashboard(request):
    """管理员 - 仪表盘统计"""
    from orders.models import Order, OrderAftersale
    from products.models import Product
    from merchants.models import Merchant

    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    total_products = Product.objects.count()
    total_merchants = Merchant.objects.count() if Merchant.objects.count() else 0
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status='pending').count()
    total_aftersales = OrderAftersale.objects.count() if 'OrderAftersale' in dir() else 0
    pending_aftersales = OrderAftersale.objects.filter(status='pending').count() if 'OrderAftersale' in dir() else 0

    return Response({
        'total_users': total_users,
        'active_users': active_users,
        'total_products': total_products,
        'total_merchants': total_merchants,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'total_aftersales': total_aftersales,
        'pending_aftersales': pending_aftersales,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_addresses(request, user_id):
    """管理员 - 查看用户配送地址列表"""
    from users.models_p1 import UserAddress
    qs = UserAddress.objects.filter(user_id=user_id, is_active=True)
    data = []
    for addr in qs:
        data.append({
            'id': addr.id,
            'name': addr.name,
            'phone': addr.phone,
            'province': addr.province,
            'city': addr.city,
            'district': addr.district,
            'detail': addr.detail,
            'postal_code': addr.postal_code,
            'is_default': addr.is_default,
            'is_active': addr.is_active,
            'created_at': addr.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response(data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_address_create(request, user_id):
    """管理员 - 为用户添加配送地址"""
    from users.models_p1 import UserAddress
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=404)

    required = ['name', 'phone', 'province', 'city', 'district', 'detail']
    for field in required:
        if not request.data.get(field):
            return Response({'error': f'缺少必填字段: {field}'}, status=400)

    addr = UserAddress.objects.create(
        user=user,
        name=request.data['name'],
        phone=request.data['phone'],
        province=request.data['province'],
        city=request.data['city'],
        district=request.data['district'],
        detail=request.data['detail'],
        postal_code=request.data.get('postal_code', ''),
        is_default=request.data.get('is_default', False),
    )
    return Response({
        'id': addr.id,
        'name': addr.name,
        'city': addr.city,
        'detail': addr.detail,
        'is_default': addr.is_default,
    }, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_address_update(request, user_id, address_id):
    """管理员 - 更新用户配送地址"""
    from users.models_p1 import UserAddress
    try:
        addr = UserAddress.objects.get(id=address_id, user_id=user_id)
    except UserAddress.DoesNotExist:
        return Response({'error': '地址不存在'}, status=404)

    for field in ['name', 'phone', 'province', 'city', 'district', 'detail', 'postal_code', 'is_active']:
        if field in request.data:
            setattr(addr, field, request.data[field])
    if 'is_default' in request.data:
        addr.is_default = request.data['is_default']

    addr.save()
    return Response({'message': '地址已更新'})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_user_address_delete(request, user_id, address_id):
    """管理员 - 删除用户配送地址"""
    from users.models_p1 import UserAddress
    try:
        addr = UserAddress.objects.get(id=address_id, user_id=user_id)
    except UserAddress.DoesNotExist:
        return Response({'error': '地址不存在'}, status=404)

    addr.is_active = False
    addr.save()
    return Response({'message': '地址已删除'})
