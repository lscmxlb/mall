"""M3-7 订阅 API：SLA、订阅类型、订阅起租/暂停/恢复/取消/计费、交付记录。"""
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.models import Currency
from partners.models import BusinessPartner
from products.models import Product
from roles.permissions import require_permission

from . import subscription_services as services
from .models import (
    ServiceLevelPlan,
    Subscription,
    SubscriptionDelivery,
    SubscriptionType,
)
from .serializers_subscription import (
    ServiceLevelPlanSerializer,
    ServiceLevelPlanWriteSerializer,
    SubscriptionBillingSerializer,
    SubscriptionDeliverySerializer,
    SubscriptionDeliveryUpdateSerializer,
    SubscriptionDeliveryWriteSerializer,
    SubscriptionListSerializer,
    SubscriptionSerializer,
    SubscriptionTypeSerializer,
    SubscriptionTypeWriteSerializer,
    SubscriptionUpdateSerializer,
    SubscriptionWriteSerializer,
)


def _get_sla(pk):
    return ServiceLevelPlan.objects.filter(pk=pk).first()


def _get_type(pk):
    return SubscriptionType.objects.filter(pk=pk).first()


def _get_subscription(pk, user):
    return (
        Subscription.objects.for_user(user)
        .select_related('partner', 'subscription_type', 'subscription_type__sla', 'sla')
        .filter(pk=pk)
        .first()
    )


def _get_delivery(pk, user):
    return (
        SubscriptionDelivery.objects.for_user(user)
        .select_related('subscription', 'sla', 'invoice', 'billing')
        .filter(pk=pk)
        .first()
    )


def _resolve_product(pk):
    product = Product.objects.filter(pk=pk).first()
    if product is None:
        return None, Response({'error': '计费商品不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return product, None


def _resolve_partner(pk):
    partner = BusinessPartner.objects.filter(pk=pk).first()
    if partner is None:
        return None, Response({'error': '客户不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return partner, None


def _resolve_type(pk):
    subscription_type = SubscriptionType.objects.filter(pk=pk).first()
    if subscription_type is None:
        return None, Response({'error': '订阅类型不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return subscription_type, None


def _resolve_currency(pk):
    currency = Currency.objects.filter(pk=pk).first()
    if currency is None:
        return None, Response({'error': '币种不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return currency, None


def _resolve_sla(pk):
    sla = ServiceLevelPlan.objects.filter(pk=pk).first()
    if sla is None:
        return None, Response({'error': '服务级别不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return sla, None


# ---------------------------------------------------------------------------
# 服务级别协议（SLA）
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:sla:view')
def sla_list(request):
    qs = ServiceLevelPlan.objects.all()
    active = request.GET.get('is_active')
    if active in ('true', 'false'):
        qs = qs.filter(is_active=active == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    serialized = ServiceLevelPlanSerializer(qs[start:start + page_size], many=True)
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serialized.data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:sla:create')
def sla_create(request):
    serializer = ServiceLevelPlanWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = services.create_service_level_plan(
            **serializer.validated_data, operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ServiceLevelPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:sla:view')
def sla_detail(request, pk):
    plan = _get_sla(pk)
    if plan is None:
        return Response({'error': '服务级别不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ServiceLevelPlanSerializer(plan).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:sla:update')
def sla_update(request, pk):
    plan = _get_sla(pk)
    if plan is None:
        return Response({'error': '服务级别不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ServiceLevelPlanWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = services.update_service_level_plan(plan, **serializer.validated_data)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ServiceLevelPlanSerializer(plan).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:sla:delete')
def sla_delete(request, pk):
    plan = _get_sla(pk)
    if plan is None:
        return Response({'error': '服务级别不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_service_level_plan(plan)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 订阅类型
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription_type:view')
def type_list(request):
    qs = SubscriptionType.objects.select_related('product', 'sla')
    active = request.GET.get('is_active')
    if active in ('true', 'false'):
        qs = qs.filter(is_active=active == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(product__title__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    serialized = SubscriptionTypeSerializer(qs[start:start + page_size], many=True)
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serialized.data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription_type:create')
def type_create(request):
    serializer = SubscriptionTypeWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    product, error = _resolve_product(data['product_id'])
    if error:
        return error
    sla = None
    if data.get('sla_id'):
        sla, error = _resolve_sla(data['sla_id'])
        if error:
            return error
    try:
        subscription_type = services.create_type(
            name=data['name'], product=product, period_unit=data['period_unit'],
            period_count=data['period_count'], price=data['price'],
            tax_rate=data['tax_rate'], auto_renew=data['auto_renew'],
            is_active=data['is_active'], note=data.get('note', ''),
            operator=request.user, billing_basis=data['billing_basis'], sla=sla,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        SubscriptionTypeSerializer(subscription_type).data, status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription_type:view')
def type_detail(request, pk):
    subscription_type = _get_type(pk)
    if subscription_type is None:
        return Response({'error': '订阅类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SubscriptionTypeSerializer(subscription_type).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription_type:update')
def type_update(request, pk):
    subscription_type = _get_type(pk)
    if subscription_type is None:
        return Response({'error': '订阅类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SubscriptionTypeWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    kwargs = {}
    if 'product_id' in data:
        product, error = _resolve_product(data['product_id'])
        if error:
            return error
        kwargs['product'] = product
    if 'sla_id' in data:
        if data['sla_id'] is None:
            kwargs['sla'] = None
        else:
            sla, error = _resolve_sla(data['sla_id'])
            if error:
                return error
            kwargs['sla'] = sla
    for field in (
        'name', 'period_unit', 'period_count', 'price', 'tax_rate',
        'auto_renew', 'is_active', 'note', 'billing_basis',
    ):
        if field in data:
            kwargs[field] = data[field]
    try:
        subscription_type = services.update_type(subscription_type, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SubscriptionTypeSerializer(subscription_type).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription_type:delete')
def type_delete(request, pk):
    subscription_type = _get_type(pk)
    if subscription_type is None:
        return Response({'error': '订阅类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_type(subscription_type)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 订阅
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:view')
def subscription_list(request):
    qs = (
        Subscription.objects.for_user(request.user)
        .select_related('partner', 'subscription_type', 'subscription_type__sla', 'sla', 'currency')
    )
    sub_status = request.GET.get('status')
    if sub_status:
        qs = qs.filter(status=sub_status)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    type_id = request.GET.get('subscription_type_id')
    if type_id:
        qs = qs.filter(subscription_type_id=type_id)
    auto_renew = request.GET.get('auto_renew')
    if auto_renew in ('true', 'false'):
        qs = qs.filter(auto_renew=auto_renew == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(partner__name__icontains=q)
            | Q(subscription_type__name__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    serialized = SubscriptionListSerializer(qs[start:start + page_size], many=True)
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serialized.data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:create')
def subscription_create(request):
    serializer = SubscriptionWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner, error = _resolve_partner(data['partner_id'])
    if error:
        return error
    subscription_type, error = _resolve_type(data['subscription_type_id'])
    if error:
        return error
    currency = None
    if data.get('currency_id'):
        currency, error = _resolve_currency(data['currency_id'])
        if error:
            return error
    sla = None
    if data.get('sla_id'):
        sla, error = _resolve_sla(data['sla_id'])
        if error:
            return error
    try:
        subscription = services.create_subscription(
            partner=partner, subscription_type=subscription_type,
            start_date=data['start_date'], quantity=data['quantity'],
            end_date=data.get('end_date'), auto_renew=data.get('auto_renew'),
            currency=currency, note=data.get('note', ''), operator=request.user,
            sla=sla,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        SubscriptionSerializer(subscription).data, status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:view')
def subscription_detail(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SubscriptionSerializer(subscription).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:update')
def subscription_update(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SubscriptionUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    fields = dict(serializer.validated_data)
    if 'sla_id' in fields:
        sla_id = fields.pop('sla_id')
        if sla_id is None:
            fields['sla'] = None
        else:
            sla, error = _resolve_sla(sla_id)
            if error:
                return error
            fields['sla'] = sla
    try:
        subscription = services.update_subscription(subscription, **fields)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SubscriptionSerializer(subscription).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:delete')
def subscription_delete(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_subscription(subscription)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


def _action_response(pk, user, action):
    subscription = _get_subscription(pk, user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        subscription = action(subscription)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SubscriptionSerializer(subscription).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:update')
def subscription_pause(request, pk):
    return _action_response(pk, request.user, services.pause_subscription)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:update')
def subscription_resume(request, pk):
    return _action_response(pk, request.user, services.resume_subscription)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:cancel')
def subscription_cancel(request, pk):
    return _action_response(pk, request.user, services.cancel_subscription)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:bill')
def subscription_bill(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        billing = services.bill_subscription(subscription, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    subscription.refresh_from_db()
    return Response({
        'billing': SubscriptionBillingSerializer(billing).data,
        'subscription': SubscriptionSerializer(subscription).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:subscription:view')
def subscription_billings(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    billings = subscription.billings.select_related('invoice').order_by('-period_start', '-id')
    return Response({
        'count': billings.count(),
        'results': SubscriptionBillingSerializer(billings, many=True).data,
    })


# ---------------------------------------------------------------------------
# 交付记录（SubscriptionDelivery）
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:view')
def subscription_deliveries(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    qs = subscription.deliveries.select_related('sla', 'invoice', 'billing')
    delivery_status = request.GET.get('status')
    if delivery_status:
        qs = qs.filter(status=delivery_status)
    sla_state = request.GET.get('sla_state')
    if sla_state:
        qs = qs.filter(sla_state=sla_state)
    qs = qs.order_by('-period_start', '-id')
    return Response({
        'count': qs.count(),
        'results': SubscriptionDeliverySerializer(qs, many=True).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def subscription_delivery_create(request, pk):
    subscription = _get_subscription(pk, request.user)
    if subscription is None:
        return Response({'error': '订阅不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SubscriptionDeliveryWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    sla = None
    if data.get('sla_id'):
        sla, error = _resolve_sla(data['sla_id'])
        if error:
            return error
    try:
        delivery = services.create_delivery(
            subscription=subscription,
            period_start=data['period_start'],
            period_end=data['period_end'],
            description=data.get('description', ''),
            quantity=data['quantity'],
            downtime_hours=data['downtime_hours'],
            sla=sla,
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        SubscriptionDeliverySerializer(delivery).data, status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:view')
def delivery_detail(request, pk):
    delivery = _get_delivery(pk, request.user)
    if delivery is None:
        return Response({'error': '交付记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SubscriptionDeliverySerializer(delivery).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_update(request, pk):
    delivery = _get_delivery(pk, request.user)
    if delivery is None:
        return Response({'error': '交付记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SubscriptionDeliveryUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    fields = dict(serializer.validated_data)
    if 'sla_id' in fields:
        sla_id = fields.pop('sla_id')
        if sla_id is None:
            fields['sla'] = None
        else:
            sla, error = _resolve_sla(sla_id)
            if error:
                return error
            fields['sla'] = sla
    try:
        delivery = services.update_delivery(delivery, **fields)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SubscriptionDeliverySerializer(delivery).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_delete(request, pk):
    delivery = _get_delivery(pk, request.user)
    if delivery is None:
        return Response({'error': '交付记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_delivery(delivery)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


def _delivery_action_response(pk, user, action):
    delivery = _get_delivery(pk, user)
    if delivery is None:
        return Response({'error': '交付记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        delivery = action(delivery)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    delivery.refresh_from_db()
    return Response(SubscriptionDeliverySerializer(delivery).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_mark_delivered(request, pk):
    return _delivery_action_response(pk, request.user, services.mark_delivery_delivered)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_respond(request, pk):
    return _delivery_action_response(pk, request.user, services.respond_delivery)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_resolve(request, pk):
    return _delivery_action_response(pk, request.user, services.resolve_delivery)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_review(request, pk):
    return _delivery_action_response(
        pk, request.user, lambda row: services.review_delivery_sla(row, operator=request.user),
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:delivery:manage')
def delivery_cancel(request, pk):
    return _delivery_action_response(pk, request.user, services.cancel_delivery)
