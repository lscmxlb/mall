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


# --- 券链 / 发券 / 分享 / 赠桶核销 ---
from django.contrib.auth import get_user_model
from django.db import transaction
from .models import CouponChain, CouponChainSlot, CouponShare

User = get_user_model()
from .serializers import CouponChainSerializer, CouponShareSerializer
from .services import (
    claim_share as claim_share_service,
    create_share as create_share_service,
    issue_chain as issue_chain_service,
    issue_coupon as issue_coupon_service,
    redeem_gift_buckets,
)


def _target_users(user_ids=None, group_id=None):
    if user_ids:
        return User.objects.filter(id__in=user_ids)
    if group_id:
        return User.objects.filter(customer_profile__customer_group_id=group_id)
    return User.objects.none()


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_share_create(request, coupon_user_id):
    try:
        cu = CouponUser.objects.select_related('coupon').get(id=coupon_user_id, user=request.user)
    except CouponUser.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        code = create_share_service(cu, request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'code': code, 'claimed': False}, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_share_claim(request, code):
    try:
        cu = claim_share_service(request.user, code)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '领取成功', 'coupon_user': CouponUserSerializer(cu).data})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def coupon_gift_redeem(request, coupon_user_id):
    try:
        cu = CouponUser.objects.select_related('coupon__gift_product').get(
            id=coupon_user_id, user=request.user,
        )
    except CouponUser.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        result = redeem_gift_buckets(cu, request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '赠桶已到账', **result})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_chains(request):
    chains = CouponChain.objects.select_related('customer_group', 'product').prefetch_related('slots__coupon')
    return Response({'count': chains.count(), 'results': CouponChainSerializer(chains, many=True).data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_chain_create(request):
    serializer = CouponChainSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    slots = request.data.get('slots') or []
    with transaction.atomic():
        chain = serializer.save()
        _save_chain_slots(chain, slots)
    chain.refresh_from_db()
    return Response(CouponChainSerializer(chain).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_chain_update(request, pk):
    try:
        chain = CouponChain.objects.get(pk=pk)
    except CouponChain.DoesNotExist:
        return Response({'error': '券链不存在'}, status=404)
    serializer = CouponChainSerializer(chain, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    slots = request.data.get('slots')
    with transaction.atomic():
        chain = serializer.save()
        if slots is not None:
            _save_chain_slots(chain, slots)
    return Response(CouponChainSerializer(chain).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_chain_delete(request, pk):
    deleted, _ = CouponChain.objects.filter(pk=pk).delete()
    if not deleted:
        return Response({'error': '券链不存在'}, status=404)
    return Response({'message': '删除成功'})


def _save_chain_slots(chain, slots):
    chain.slots.all().delete()
    for index, item in enumerate(slots, start=1):
        coupon_id = item.get('coupon') if isinstance(item, dict) else item
        if not coupon_id:
            continue
        sort = item.get('sort', index) if isinstance(item, dict) else index
        CouponChainSlot.objects.create(
            chain=chain, coupon_id=coupon_id, sort=sort,
            unlock_after_use=bool(item.get('unlock_after_use', True)) if isinstance(item, dict) else True,
        )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_issue(request):
    coupon_id = request.data.get('coupon')
    user_ids = request.data.get('user_ids') or []
    group_id = request.data.get('group')
    if not coupon_id:
        return Response({'error': '请选择优惠券'}, status=400)
    try:
        coupon = Coupon.objects.get(pk=coupon_id)
    except Coupon.DoesNotExist:
        return Response({'error': '优惠券不存在'}, status=404)
    targets = _target_users(user_ids, group_id)
    if not targets.exists():
        return Response({'error': '请选择发放对象'}, status=400)
    issued, failed = 0, []
    for user in targets:
        try:
            issue_coupon_service(user, coupon)
            issued += 1
        except ValueError as exc:
            failed.append({'user_id': user.pk, 'error': str(exc)})
    return Response({'issued': issued, 'failed': failed})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_chain_issue(request):
    chain_id = request.data.get('chain')
    user_ids = request.data.get('user_ids') or []
    group_id = request.data.get('group')
    try:
        chain = CouponChain.objects.get(pk=chain_id)
    except (CouponChain.DoesNotExist, TypeError):
        return Response({'error': '券链不存在'}, status=404)
    targets = _target_users(user_ids, group_id)
    if not targets.exists():
        return Response({'error': '请选择发放对象'}, status=400)
    issued, failed = 0, []
    for user in targets:
        try:
            issue_chain_service(user, chain)
            issued += 1
        except ValueError as exc:
            failed.append({'user_id': user.pk, 'error': str(exc)})
    return Response({'issued': issued, 'failed': failed})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def coupon_admin_shares(request):
    shares = CouponShare.objects.select_related('coupon_user__coupon', 'coupon_user__user', 'claimed_by')
    serializer = CouponShareSerializer(shares, many=True)
    return Response({'count': shares.count(), 'results': serializer.data})
