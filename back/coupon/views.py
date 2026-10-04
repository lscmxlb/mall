from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import Coupon, CouponUser, CouponUsageLog
from .serializers import CouponSerializer, CouponUserSerializer, CouponUsageLogSerializer


# --- Public APIs ---
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def coupon_list_available(request):
    """可领取的优惠券列表"""
    now = timezone.now()
    coupons = Coupon.objects.filter(
        status='active', start_at__lte=now, end_at__gte=now
    )
    # Filter out already claimed coupons
    claimed_ids = CouponUser.objects.filter(user=request.user).values_list('coupon_id', flat=True)
    coupons = coupons.exclude(id__in=claimed_ids)
    serializer = CouponSerializer(coupons, many=True)
    return Response({'count': coupons.count(), 'results': serializer.data})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_claim(request, coupon_id):
    """领取优惠券"""
    try:
        coupon = Coupon.objects.get(id=coupon_id, status='active')
    except Coupon.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=404)

    now = timezone.now()
    if coupon.start_at > now or coupon.end_at < now:
        return Response({'error': '优惠券不在有效期内'}, status=400)
    if CouponUser.objects.filter(user=request.user, coupon=coupon).exists():
        return Response({'error': '已领取过该优惠券'}, status=400)
    if coupon.total_count > 0 and coupon.used_count >= coupon.total_count:
        return Response({'error': '优惠券已领完'}, status=400)

    CouponUser.objects.create(user=request.user, coupon=coupon)
    return Response({'message': '领取成功'}, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def coupon_my_list(request):
    """我的优惠券"""
    user_coupons = CouponUser.objects.filter(user=request.user)
    s = request.GET.get('status')
    if s:
        user_coupons = user_coupons.filter(status=s)
    serializer = CouponUserSerializer(user_coupons, many=True)
    return Response({'count': user_coupons.count(), 'results': serializer.data})


# --- Order Integration ---
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_calculate(request, coupon_user_id):
    """计算优惠券可抵扣金额（用于订单预览）"""
    try:
        cu = CouponUser.objects.get(id=coupon_user_id, user=request.user, status='unused')
    except CouponUser.DoesNotExist:
        return Response({'error': '优惠券不可用'}, status=404)

    coupon = cu.coupon
    order_amount = request.data.get('order_amount', 0)

    if coupon.min_order_amount > 0 and float(order_amount) < float(coupon.min_order_amount):
        return Response({'error': f'订单金额需满¥{coupon.min_order_amount}'}, status=400)

    discount = 0
    if coupon.type == 'discount':
        discount = float(coupon.value)
    elif coupon.type == 'percentage':
        discount = float(order_amount) * float(coupon.value)
        if coupon.max_discount and discount > float(coupon.max_discount):
            discount = float(coupon.max_discount)
    elif coupon.type == 'free_shipping':
        discount = 0  # 包邮券不抵扣金额

    return Response({
        'coupon_name': coupon.name,
        'coupon_type': coupon.type,
        'order_amount': order_amount,
        'discount': round(discount, 2),
        'final_amount': round(float(order_amount) - discount, 2),
    })


# --- Admin APIs ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_list(request):
    coupons = Coupon.objects.all()
    s = request.GET.get('status')
    if s:
        coupons = coupons.filter(status=s)
    serializer = CouponSerializer(coupons, many=True)
    return Response({'count': coupons.count(), 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_create(request):
    serializer = CouponSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_update(request, pk):
    try:
        coupon = Coupon.objects.get(pk=pk)
    except Coupon.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=404)
    serializer = CouponSerializer(coupon, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_delete(request, pk):
    try:
        Coupon.objects.get(pk=pk).delete()
        return Response({'message': '删除成功'})
    except Coupon.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=404)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_usage_logs(request):
    logs = CouponUsageLog.objects.select_related('coupon_user', 'order').all()
    serializer = CouponUsageLogSerializer(logs, many=True)
    return Response({'count': logs.count(), 'results': serializer.data})
