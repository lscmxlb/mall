from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from roles.services import has_permission

from .models import Channel, Order, OrderContract, OrderItem, OrderLog, Payment, Refund
from .serializers import (
    ContractSerializer,
    ChannelSerializer,
    OrderListSerializer, OrderDetailSerializer, OrderCreateSerializer,
    OrderSerializer, OrderItemSerializer, OrderLogSerializer, OrderItemCreateSerializer,
    PaymentSerializer, PaymentCreateSerializer,
    RefundListSerializer, RefundDetailSerializer, RefundCreateSerializer,
)
from .services import (
    STATUS_TRANSITIONS, cancel_order, complete_order, mark_store_order_ready,
    pay_order, pickup_store_order, product_image_url, refund_order, transition_order,
)


# ========== 行级访问控制（P4-5） ==========
# 订单访问规则：超管 / 平台侧权限键 / 买家本人 / 主理该订单入驻商的账号。
# 商户控制台（/api/merchant/）走 merchant:* 键 + 同一「主理」判据，两平面互不放行反向权限。

def _owned_merchant_ids(user):
    return set(user.owned_merchants.values_list('id', flat=True))


def _can_read_order(user, order):
    if user.is_superuser or order.user_id == user.pk:
        return True
    owned = _owned_merchant_ids(user)
    if owned and order.merchant_id in owned:
        return True
    if not has_permission(user, 'mall:order:view'):
        return False
    # 平台侧权限键之上再套数据范围（组织维度）：越权等同不存在
    return Order.objects.for_user(user).filter(pk=order.pk).exists()


def _can_operate_order(user, order):
    if user.is_superuser or order.user_id == user.pk:
        return True
    owned = _owned_merchant_ids(user)
    if owned and order.merchant_id in owned:
        return True
    if not has_permission(user, 'mall:order:update'):
        return False
    return Order.objects.for_user(user).filter(pk=order.pk).exists()


# ========== 渠道 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def channel_list(request):
    """销售渠道列表"""
    qs = Channel.objects.all()
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    return Response({'results': ChannelSerializer(qs, many=True).data, 'count': qs.count()})


# ========== 订单管理 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_list(request):
    """订单列表（支持按用户、商户、渠道、状态筛选）

    拆单（P4-3）：C 端只展示主单（子单进度在详情聚合呈现）；商户/管理端可见子单。
    """
    user = request.user
    qs = Order.objects.select_related('merchant', 'channel', 'user', 'mall').prefetch_related(
        'items', 'sub_orders', 'sub_orders__items'
    ).all()

    # 非管理员：商户按主理商户、平台侧按数据范围、C 端只能看自己的订单
    if not user.is_superuser:
        if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
            merchant_ids = user.owned_merchants.values_list('id', flat=True)
            qs = qs.filter(merchant_id__in=merchant_ids)
        elif has_permission(user, 'mall:order:view'):
            qs = qs.for_user(user)
        else:
            qs = qs.filter(user=user, parent_order__isnull=True)

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)
    channel = request.GET.get('channel')
    if channel:
        qs = qs.filter(channel__code=channel)
    user_keyword = (request.GET.get('user') or '').strip()
    if user_keyword:
        from django.db.models import Q

        qs = qs.filter(
            Q(user__username__icontains=user_keyword)
            | Q(user__email__icontains=user_keyword)
            | Q(user__first_name__icontains=user_keyword)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    orders = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': OrderListSerializer(orders, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_detail(request, pk):
    """订单详情（拆单主单聚合子单商品与状态）"""
    try:
        order = Order.objects.select_related('merchant', 'channel', 'mall', 'store__store').prefetch_related(
            'items__product', 'items__base_product', 'items__sku', 'payments', 'refunds', 'reviews', 'aftersales',
            'sub_orders__merchant', 'sub_orders__items__product', 'sub_orders__items__base_product',
            'sub_orders__items__sku',
        ).get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    if not _can_read_order(request.user, order):
        return Response({'error': '订单不存在'}, status=404)
    return Response(OrderDetailSerializer(order, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_create(request):
    """创建订单（渠道下单，库存下单锁定）"""
    serializer = OrderCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        order = serializer.save()
        return Response(OrderDetailSerializer(order).data, status=201)
    import logging
    logger = logging.getLogger(__name__)
    logger.error(f'[order_create] serializer.errors: {serializer.errors}')
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_preview(request):
    """订单预览（计算总价、库存校验，不创建订单）"""
    from products.models import Product, Sku
    from warehouse.services import available_stock
    items_data = request.data.get('items', [])
    coupon_user_id = request.data.get('coupon_user_id')
    channel_code = request.data.get('channel_code') or 'mall'
    store = None

    if not items_data:
        return Response({'error': '请至少选择一件商品'}, status=400)

    if channel_code == 'store':
        from store.models import Store

        store = Store.objects.filter(pk=request.data.get('store_id')).first()
        if store is None:
            return Response({'error': '自提门店不存在'}, status=400)
        if store.status != 'open' or not store.is_pickup_point:
            return Response({'error': f'门店「{store.name}」当前不可自提'}, status=400)

    total_amount = 0
    items_preview = []
    validated_items = []
    errors = []

    for idx, item in enumerate(items_data):
        product_id = item.get('product_id')
        sku_id = item.get('sku_id')
        quantity = item.get('quantity', 1)

        if quantity <= 0:
            errors.append(f'第{idx+1}项商品数量必须大于0')
            continue

        try:
            product = Product.objects.get(pk=product_id)
        except Product.DoesNotExist:
            errors.append(f'商品ID {product_id} 不存在')
            continue

        if product.status != 'published':
            errors.append(f'商品「{product.title}」已下架')
            continue

        if channel_code == 'store' and not product.store_listings.filter(
            store=store, status='on_sale',
        ).exists():
            errors.append(f'商品「{product.title}」未在该门店上架')
            continue

        sku = None
        if sku_id:
            sku = Sku.objects.filter(pk=sku_id, product=product).first()
            if sku is None:
                errors.append(f'第{idx+1}项商品规格不存在')
                continue
        elif not product.has_specs:
            sku = product.skus.filter(is_active=True).order_by('id').first()
        if sku is None:
            errors.append(f'商品「{product.title}」请选择规格')
            continue

        avail = available_stock(sku)
        if avail < quantity:
            errors.append(f'商品「{product.title}」库存不足（可用: {avail}）')
            continue

        unit_price = float(sku.price)
        item_total = round(unit_price * quantity, 2)
        total_amount += item_total
        items_preview.append({
            'product_id': product_id,
            'sku_id': sku.id,
            'sku_code': sku.code,
            'product_name': product.title,
            'quantity': quantity,
            'unit_price': unit_price,
            'subtotal': item_total,
            'stock': avail,
        })
        validated_items.append({'product': product, 'quantity': quantity})

    if errors:
        return Response({'errors': errors}, status=400)

    from water.pricing import quote_water_order, validate_water_delivery

    try:
        delivery_type = int(request.data.get('delivery_type') or 2)
    except (TypeError, ValueError):
        return Response({'errors': ['履约方式不正确']}, status=400)
    if delivery_type not in (1, 2):
        return Response({'errors': ['履约方式不正确']}, status=400)
    deposit_count = request.data.get('deposit_count')
    try:
        water_quote = quote_water_order(
            request.user, validated_items,
            delivery_type=delivery_type, deposit_count=deposit_count,
        )
        validate_water_delivery(water_quote, delivery_type)
    except ValueError as exc:
        return Response({'errors': [str(exc)]}, status=400)

    # 计算优惠券折扣（显式选择则校验；未选择时返回当前金额可用的券供前端自动匹配）
    from coupon.models import CouponUser
    from coupon.services import evaluate_coupon, list_usable_coupons

    discount_amount = 0
    coupon_info = None
    candidates = list_usable_coupons(request.user, total_amount)
    # 自动匹配只取实际抵扣 > 0 的最优券（包邮券接入运费模型前不自动占用）
    auto_coupon_id = next(
        (item['id'] for item in candidates if item['discount'] > 0), None,
    )
    if coupon_user_id:
        try:
            cu = CouponUser.objects.select_related('coupon').get(
                id=coupon_user_id, user=request.user,
            )
            info = evaluate_coupon(cu, total_amount)
            discount_amount = float(info['discount'])
            coupon_info = {
                'id': info['id'],
                'name': info['name'],
                'type': info['type'],
                'discount': discount_amount,
            }
        except CouponUser.DoesNotExist:
            coupon_info = {'error': '优惠券不可用'}
        except ValueError as exc:
            coupon_info = {'error': str(exc)}

    coupon_candidates = [
        {
            'id': item['id'],
            'name': item['name'],
            'type': item['type'],
            'value': str(item['value']),
            'max_discount': (
                str(item['max_discount']) if item['max_discount'] is not None else None
            ),
            'discount': float(item['discount']),
            'final_amount': float(item['final_amount']),
            'min_order_amount': float(item['min_order_amount']),
            'description': item['description'],
            'end_at': item['end_at'].isoformat(),
        }
        for item in candidates
    ]

    delivery_fee = float(water_quote['delivery_fee'])
    deposit_amount = float(water_quote['deposit_amount'])
    pay_amount = round(total_amount - discount_amount + delivery_fee + deposit_amount, 2)

    return Response({
        'items': items_preview,
        'total_amount': round(total_amount, 2),
        'goods_amount': round(total_amount, 2),
        'discount_amount': discount_amount,
        'delivery_fee': delivery_fee,
        'deposit_amount': deposit_amount,
        'final_amount': pay_amount,
        'pay_amount': pay_amount,
        'water': {
            **water_quote,
            'deposit_amount': str(water_quote['deposit_amount']),
            'delivery_fee': str(water_quote['delivery_fee']),
        },
        'coupon': coupon_info,
        'coupon_candidates': coupon_candidates,
        'auto_coupon_id': auto_coupon_id,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_transition(request, pk):
    """订单状态流转"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if not _can_operate_order(request.user, order):
        return Response({'error': '无权操作该订单'}, status=403)

    target_status = request.data.get('status')
    if not target_status:
        return Response({'error': '请指定目标状态'}, status=400)

    try:
        transition_order(order, target_status, operator=request.user,
                         reason=request.data.get('reason', ''))
    except ValueError as e:
        valid_next = sorted(STATUS_TRANSITIONS.get(order.status, []))
        return Response({
            'error': str(e),
            'valid_next': valid_next,
        }, status=400)

    return Response({
        'message': f'订单已变更为 {order.get_status_display()}',
        'status': order.status,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_confirm(request, pk):
    """商户确认订单"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if not _can_operate_order(request.user, order):
        return Response({'error': '无权操作该订单'}, status=403)

    try:
        transition_order(order, 'confirmed', operator=request.user, reason='商户确认')
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({'message': '订单已确认', 'status': 'confirmed'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_complete(request, pk):
    """商户完成订单（发货/完成服务）；买家确认收货亦走此接口"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if not _can_operate_order(request.user, order):
        return Response({'error': '无权操作该订单'}, status=403)

    try:
        complete_order(order, operator=request.user)
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({'message': '订单已完成', 'status': 'delivered'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_cancel(request, pk):
    """取消订单（释放锁定库存）"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if not _can_operate_order(request.user, order):
        return Response({'error': '无权操作该订单'}, status=403)

    if order.parent_order_id:
        return Response({'message': '子订单不可单独取消，请通过主订单取消'}, status=400)

    try:
        cancel_order(order, operator=request.user, reason=request.data.get('reason', '取消订单'))
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({'message': '订单已取消', 'status': 'cancelled'})


# ========== 门店自提（D16） ==========

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_order_ready(request, pk):
    """门店备货完成：订单进入待自提（返回自提码）。"""
    try:
        order = Order.objects.select_related('store__store').get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    try:
        ext = mark_store_order_ready(
            order, operator=request.user, remark=request.data.get('remark', ''),
        )
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({
        'message': '备货完成，等待顾客自提',
        'status': order.status,
        'pickup_code': ext.pickup_code,
        'pickup_status': ext.pickup_status,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_order_pickup(request, pk):
    """到店自提核销：订单完成（自提单 delivered）。"""
    try:
        order = Order.objects.select_related('store__store').get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    try:
        ext = pickup_store_order(
            order, operator=request.user, remark=request.data.get('remark', ''),
        )
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({
        'message': '自提核销成功',
        'status': order.status,
        'pickup_code': ext.pickup_code,
        'pickup_status': ext.pickup_status,
    })


# ========== 支付 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def payment_list(request):
    """支付列表"""
    qs = Payment.objects.select_related('order').all()
    user = request.user
    if not user.is_superuser:
        if has_permission(user, 'mall:order:view'):
            qs = qs.filter(order__in=Order.objects.for_user(user).values('pk'))
        else:
            qs = qs.filter(order__user=user)
    order_id = request.GET.get('order')
    if order_id:
        qs = qs.filter(order_id=order_id)
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return Response(PaymentSerializer(qs, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def payment_create(request):
    """创建支付记录（确认支付，触发销售出库）"""
    serializer = PaymentCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        payment = serializer.save()
        return Response(PaymentSerializer(payment).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_payments(request, order_id):
    """订单的支付记录"""
    order = Order.objects.filter(pk=order_id).first()
    if order is None or not _can_read_order(request.user, order):
        return Response({'error': '订单不存在'}, status=404)
    payments = Payment.objects.filter(order_id=order_id)
    return Response(PaymentSerializer(payments, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_pay(request, order_id):
    """订单支付接口"""
    try:
        order = Order.objects.get(id=order_id, user=request.user)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)

    if order.parent_order_id:
        return Response({'message': '子订单不可单独支付，请通过主订单支付'}, status=400)
    if order.status != 'pending':
        return Response({'message': '订单状态不允许支付'}, status=400)

    payment_method = request.data.get('payment_method', 'alipay')

    # 微信支付：插件通道优先；未开通插件时仅 DEBUG 下走模拟通道
    if payment_method == 'wechat':
        scene = (request.data.get('scene') or 'mp').lower()
        from service_plugins.protocol import ServicePluginError
        from .payment_gateway import create_wechat_payment
        try:
            plugin_result = create_wechat_payment(order, request, scene=scene)
        except ServicePluginError as e:
            return Response({'message': f'微信支付失败：{e}'}, status=400)
        if plugin_result is not None:
            return Response({
                'message': '请完成支付',
                'pay_method': 'jsapi' if plugin_result.get('scene', scene) != 'h5' else 'h5',
                'pay_params': plugin_result.get('pay_params'),
                'mweb_url': plugin_result.get('h5_url'),
                'order_id': order.id,
                'debug': plugin_result.get('debug', False),
                'channel': 'plugin',
            })

        from .wechat_pay import WechatPayService
        try:
            if scene == 'h5':
                pay_result = WechatPayService.h5_prepay(order)
            else:
                pay_result = WechatPayService.jsapi_prepay(order)
            return Response({
                'message': '请完成支付',
                'pay_method': pay_result.get('pay_method', 'jsapi'),
                'pay_params': pay_result.get('pay_params'),
                'mweb_url': pay_result.get('mweb_url'),
                'order_id': order.id,
                'debug': pay_result.get('debug', False),
                'channel': 'legacy',
            })
        except RuntimeError as e:
            return Response({'message': str(e)}, status=400)

    # 银盛支付：仅插件通道（第二支付通道，未开通不落确认式）
    if payment_method == 'yspay':
        scene = (request.data.get('scene') or 'mp').lower()
        from service_plugins.protocol import ServicePluginError
        from .payment_gateway import create_yspay_payment
        try:
            plugin_result = create_yspay_payment(order, request, scene=scene)
        except ServicePluginError as e:
            return Response({'message': f'银盛支付失败：{e}'}, status=400)
        if plugin_result is None:
            return Response({'message': '该店铺未开通银盛支付'}, status=400)
        return Response({
            'message': '请完成支付',
            'pay_method': 'h5' if plugin_result.get('scene') == 'h5' else 'jsapi',
            'pay_params': plugin_result.get('pay_params'),
            'mweb_url': plugin_result.get('redirect_url'),
            'order_id': order.id,
            'debug': plugin_result.get('debug', False),
            'channel': 'plugin',
        })

    # 其他支付方式：直接支付成功（销售出库）
    try:
        pay_order(order, payment_method=payment_method, operator=request.user)
    except ValueError as e:
        return Response({'message': str(e)}, status=400)

    return Response({'message': '支付成功', 'status': order.status})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_pay_sync(request, order_id):
    """支付结果同步：插件通道查单落账；未开通插件时调试环境确认式回退。

    幂等：订单已落账/已取消直接返回当前状态；重复查单落账由 pay_order_if_pending 兜底。
    """
    try:
        order = Order.objects.get(id=order_id, user=request.user)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)

    if order.parent_order_id:
        return Response({'message': '子订单不可单独支付，请通过主订单同步'}, status=400)
    if order.status != 'pending':
        paid = order.status != 'cancelled'
        return Response({
            'message': '订单已支付' if paid else '订单已取消',
            'paid': paid,
            'status': order.status,
        })

    from service_plugins.protocol import ServicePluginError, debug_fallback_enabled
    from .payment_gateway import sync_wechat_payment, sync_yspay_payment

    # 银盛支付：仅插件通道查单落账（无确认式回退）
    if (request.data.get('payment_method') or 'wechat').lower() == 'yspay':
        try:
            result = sync_yspay_payment(order, request)
        except ServicePluginError as e:
            return Response({'message': f'银盛支付查询失败：{e}'}, status=400)
        if result is None:
            return Response({'message': '该店铺未开通银盛支付'}, status=400)
        order.refresh_from_db()
        return Response({
            'message': '支付成功' if result['paid'] else '支付未完成',
            'paid': result['paid'],
            'status': order.status,
            'trade_state': result['trade_state'],
            'debug': result.get('debug', False),
        })

    try:
        result = sync_wechat_payment(order, request)
    except ServicePluginError as e:
        return Response({'message': f'微信支付查询失败：{e}'}, status=400)

    if result is None:
        # 插件未开通：调试环境按旧确认式通道落账；生产拒绝
        if debug_fallback_enabled():
            try:
                pay_order(
                    order, payment_method='wechat',
                    transaction_id=f'WX{order.order_number}', operator=request.user,
                    remark='确认式支付（调试回退）',
                )
            except ValueError as e:
                return Response({'message': str(e)}, status=400)
            return Response({
                'message': '支付成功', 'paid': True,
                'status': order.status, 'debug': True,
            })
        return Response({'message': '该店铺未开通微信支付'}, status=400)

    order.refresh_from_db()
    return Response({
        'message': '支付成功' if result['paid'] else '支付未完成',
        'paid': result['paid'],
        'status': order.status,
        'trade_state': result['trade_state'],
        'debug': result.get('debug', False),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pay_channels(request):
    """商城可用支付通道（按租户插件开通状态实时判定）"""
    from .payment_gateway import available_channels
    return Response({'results': available_channels(getattr(request, 'tenant', None))})


# ========== 退款 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def refund_list(request):
    """退款列表（商户看自己的，用户看自己的）"""
    user = request.user
    qs = Refund.objects.select_related('order', 'merchant').all()

    if not user.is_superuser:
        if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
            merchant_ids = user.owned_merchants.values_list('id', flat=True)
            qs = qs.filter(merchant_id__in=merchant_ids)
        elif has_permission(user, 'mall:order:view'):
            qs = qs.filter(order__in=Order.objects.for_user(user).values('pk'))
        else:
            qs = qs.filter(order__user=user)

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    refunds = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': RefundListSerializer(refunds, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def refund_detail(request, pk):
    """退款详情"""
    try:
        refund = Refund.objects.select_related('order', 'merchant', 'handled_by').get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)
    if not _can_read_order(request.user, refund.order):
        return Response({'error': '退款不存在'}, status=404)
    return Response(RefundDetailSerializer(refund).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def refund_create(request):
    """申请退款（C端用户）"""
    serializer = RefundCreateSerializer(data=request.data)
    if serializer.is_valid():
        order = serializer.validated_data['order']
        # 只有已确认/已发货/已送达的订单可以退款
        if order.status not in ('confirmed', 'shipped', 'delivered'):
            return Response({'error': '当前订单状态不允许退款'}, status=400)
        refund = serializer.save()
        return Response(RefundDetailSerializer(refund).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def refund_approve(request, pk):
    """批准退款（商户/平台）"""
    try:
        refund = Refund.objects.select_related('order').get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)

    if refund.status != 'pending':
        return Response({'error': '退款已处理'}, status=400)

    # 支付插件退款：按订单实际支付通道择一（微信/银盛）；失败则不批准（资金未退不推进业务状态）
    from service_plugins.protocol import ServicePluginError
    from .payment_gateway import refund_wechat_payment, refund_yspay_payment
    try:
        wechat_refund = refund_wechat_payment(refund.order, request, reason=f'退款#{refund.id}批准')
    except ServicePluginError as e:
        return Response({'error': f'微信退款失败：{e}'}, status=400)
    yspay_refund = None
    if wechat_refund is None:
        try:
            yspay_refund = refund_yspay_payment(refund.order, request, reason=f'退款#{refund.id}批准')
        except ServicePluginError as e:
            return Response({'error': f'银盛退款失败：{e}'}, status=400)

    refund.status = 'approved'
    refund.handled_at = timezone.now()
    refund.handled_by = request.user
    refund.save(update_fields=['status', 'handled_at', 'handled_by'])

    # 更新订单状态
    try:
        refund_order(refund.order, operator=request.user, reason=f'退款#{refund.id}批准')
    except ValueError:
        refund.order.status = 'refunded'
        refund.order.save(update_fields=['status'])

    return Response({
        'message': '退款已批准',
        'status': 'approved',
        'wechat_refund': wechat_refund or None,
        'yspay_refund': yspay_refund or None,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def refund_reject(request, pk):
    """拒绝退款（商户/平台）"""
    try:
        refund = Refund.objects.get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)

    if refund.status != 'pending':
        return Response({'error': '退款已处理'}, status=400)

    refund.status = 'rejected'
    refund.handled_at = timezone.now()
    refund.handled_by = request.user
    refund.save(update_fields=['status', 'handled_at', 'handled_by'])

    return Response({'message': '退款已拒绝', 'status': 'rejected'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_refunds(request, order_id):
    """订单的退款记录"""
    order = Order.objects.filter(pk=order_id).first()
    if order is None or not _can_read_order(request.user, order):
        return Response({'error': '订单不存在'}, status=404)
    refunds = Refund.objects.filter(order_id=order_id)
    return Response(RefundListSerializer(refunds, many=True).data)


# ========== 兼容旧接口 ==========

@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def order_update(request, pk):
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    serializer = OrderSerializer(order, data=request.data, partial=True)
    if serializer.is_valid():
        order = serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def order_delete(request, pk):
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    order.delete()
    return Response({'message': '订单已删除'}, status=204)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_items(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    if not _can_read_order(request.user, order):
        return Response({'error': '订单不存在'}, status=404)
    items = order.items.select_related('product', 'sku').all()
    serializer = OrderItemSerializer(items, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_item_create(request, order_id):
    """旧接口：向订单追加订单项（按 SKU 计价，不触发库存变更）"""
    from products.models import Product, Sku

    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    product = Product.objects.filter(id=request.data.get('product_id')).first()
    sku = Sku.objects.filter(id=request.data.get('sku_id'), product=product).first() if product else None
    if product is None:
        return Response({'error': '商品不存在'}, status=400)
    if sku is None:
        if product.has_specs:
            return Response({'error': '请指定商品规格'}, status=400)
        sku = product.skus.filter(is_active=True).order_by('id').first()
        if sku is None:
            return Response({'error': '商品无可用规格'}, status=400)

    try:
        quantity = int(request.data.get('quantity', 1))
    except (TypeError, ValueError):
        return Response({'error': '数量必须为整数'}, status=400)
    if quantity <= 0:
        return Response({'error': '数量必须大于0'}, status=400)

    item = OrderItem.objects.create(
        order=order,
        product=product,
        sku=sku,
        sku_code=sku.code,
        product_name=product.title,
        product_image=product_image_url(product),
        quantity=quantity,
        unit_price=sku.price,
        total_price=sku.price * quantity,
    )
    return Response(OrderItemSerializer(item).data, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_logs(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    logs = order.orderlog_set.all()
    serializer = OrderLogSerializer(logs, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_log_create(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    serializer = OrderLogSerializer(data=request.data)
    if serializer.is_valid():
        log = serializer.save(order=order)
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


# ========== 电子合同（PLG-5：大鸿签） ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def order_contract_detail(request, order_id):
    """订单最新电子合同（管理端；无合同时 contract 为 null）"""
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)
    from .contract_gateway import ehq_plugin_enabled, latest_contract
    contract = latest_contract(order)
    return Response({
        'contract': ContractSerializer(contract).data if contract else None,
        'plugin_enabled': ehq_plugin_enabled(getattr(request, 'tenant', None)),
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def order_contract_create(request, order_id):
    """发起电子合同签署（管理端）"""
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)
    from service_plugins.protocol import ServicePluginError
    from .contract_gateway import create_order_contract
    try:
        contract = create_order_contract(
            order, request,
            title=request.data.get('title', ''),
            signer_name=request.data.get('signer_name', ''),
            signer_phone=request.data.get('signer_phone', ''),
        )
    except ServicePluginError as e:
        return Response({'message': str(e)}, status=400)
    return Response(ContractSerializer(contract).data, status=201)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def order_contract_sync(request, order_id):
    """主动查询并同步合同状态（管理端）"""
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)
    from service_plugins.protocol import ServicePluginError
    from .contract_gateway import latest_contract, sync_order_contract
    contract = latest_contract(order)
    if contract is None:
        return Response({'message': '暂无电子合同'}, status=404)
    try:
        contract = sync_order_contract(contract, request)
    except ServicePluginError as e:
        return Response({'message': f'合同状态同步失败：{e}'}, status=400)
    return Response(ContractSerializer(contract).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def order_contract_revoke(request, order_id):
    """撤销电子合同（管理端，仅签署前）"""
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)
    from service_plugins.protocol import ServicePluginError
    from .contract_gateway import latest_contract, revoke_order_contract
    contract = latest_contract(order)
    if contract is None:
        return Response({'message': '暂无电子合同'}, status=404)
    try:
        contract = revoke_order_contract(contract, request)
    except ServicePluginError as e:
        return Response({'message': str(e)}, status=400)
    return Response(ContractSerializer(contract).data)
