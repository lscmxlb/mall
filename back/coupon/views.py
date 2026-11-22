from decimal import Decimal, InvalidOperation

from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Coupon, CouponUser, CouponUsageLog
from .serializers import CouponSerializer, CouponUsageLogSerializer, CouponUserSerializer
from .services import available_coupons, claim_coupon, evaluate_coupon, my_coupons


# --- Public APIs ---
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def coupon_list_available(request):
    """可领取的优惠券列表（有效期内、未领取、未领完）"""
    coupons = available_coupons(request.user)
    return Response({
        'count': len(coupons),
        'results': CouponSerializer(coupons, many=True).data,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_claim(request, coupon_id):
    """领取优惠券"""
    try:
        coupon_user = claim_coupon(request.user, coupon_id)
    except ValueError as exc:
        code = status.HTTP_404_NOT_FOUND if '不存在' in str(exc) else status.HTTP_400_BAD_REQUEST
        return Response({'error': str(exc)}, status=code)
    return Response({
        'message': '领取成功',
        'coupon_user': CouponUserSerializer(coupon_user).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def coupon_my_list(request):
    """我的优惠券（读取前自动刷新过期状态）"""
    user_coupons = my_coupons(request.user, request.GET.get('status'))
    return Response({
        'count': user_coupons.count(),
        'results': CouponUserSerializer(user_coupons, many=True).data,
    })


# --- Order Integration ---
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_calculate(request, coupon_user_id):
    """计算优惠券可抵扣金额（用于订单预览）"""
    try:
        cu = CouponUser.objects.select_related('coupon').get(
            id=coupon_user_id, user=request.user,
        )
    except CouponUser.DoesNotExist:
        return Response({'error': '优惠券不可用'}, status=status.HTTP_404_NOT_FOUND)

    try:
        order_amount = Decimal(str(request.data.get('order_amount', 0)))
    except (InvalidOperation, TypeError, ValueError):
        return Response({'error': '订单金额不合法'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        info = evaluate_coupon(cu, order_amount)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response({
        'coupon_name': info['name'],
        'coupon_type': info['type'],
        'order_amount': info['order_amount'],
        'discount': info['discount'],
        'final_amount': info['final_amount'],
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
