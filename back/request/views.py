"""工单 API（M4-8）。"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import Request, RequestType
from .serializers import (
    RequestAssignWriteSerializer,
    RequestEscalateWriteSerializer,
    RequestFromAftersaleSerializer,
    RequestFromEmailSerializer,
    RequestLinkAftersaleSerializer,
    RequestListSerializer,
    RequestSerializer,
    RequestToAftersaleSerializer,
    RequestTypeSerializer,
    RequestTypeWriteSerializer,
    RequestUpdateSerializer,
    RequestUpdateWriteSerializer,
    RequestWriteSerializer,
)

User = get_user_model()


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _request(pk):
    return Request.objects.select_related(
        'request_type', 'requester', 'assigned_to', 'partner').filter(pk=pk).first()


def _user(pk):
    return User.objects.filter(pk=pk).first() if pk else None


def _type(pk):
    return RequestType.objects.filter(pk=pk).first() if pk else None


def _partner(pk):
    if not pk:
        return None
    from partners.models import BusinessPartner

    return BusinessPartner.objects.filter(pk=pk).first()


def _aftersale(pk):
    if not pk:
        return None
    from orders.models import OrderAftersale

    return OrderAftersale.objects.filter(pk=pk).first()


def _order(pk):
    if not pk:
        return None
    from orders.models import Order

    return Order.objects.filter(pk=pk).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:type:view')
def type_list(request):
    qs = RequestType.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), RequestTypeSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:type:manage')
def type_create(request):
    serializer = RequestTypeWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        request_type = services.create_request_type(
            code=data.get('code', ''), name=data.get('name', ''),
            response_hours=data.get('response_hours', 4),
            resolve_hours=data.get('resolve_hours', 48),
            auto_escalate=data.get('auto_escalate', True),
            description=data.get('description', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestTypeSerializer(request_type).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:type:view')
def type_detail(request, pk):
    request_type = _type(pk)
    if request_type is None:
        return Response({'error': '工单类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(RequestTypeSerializer(request_type).data)
    if not _has(request, 'request:type:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        request_type.is_active = False
        request_type.save(update_fields=['is_active', 'updated_at'])
        return Response({'ok': True})
    serializer = RequestTypeWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        request_type = services.update_request_type(
            request_type, **serializer.validated_data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestTypeSerializer(request_type).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:view')
def ticket_list(request):
    qs = Request.objects.select_related('request_type', 'requester', 'assigned_to')
    if request.GET.get('q'):
        q = request.GET['q']
        qs = qs.filter(Q(code__icontains=q) | Q(summary__icontains=q))
    for key, field in (('status', 'status'), ('priority', 'priority'),
                       ('type_id', 'request_type_id'), ('assigned_to', 'assigned_to_id')):
        if request.GET.get(key):
            qs = qs.filter(**{field: request.GET[key]})
    if request.GET.get('overdue') in ('1', 'true'):
        from django.utils import timezone

        now = timezone.now()
        qs = qs.filter(status__in=('new', 'in_progress')).filter(
            Q(first_response_at__isnull=True, due_response_at__lt=now) |
            Q(resolved_at__isnull=True, due_resolve_at__lt=now))
    return _paginate(request, qs.order_by('-created_at'), RequestListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:create')
def ticket_create(request):
    serializer = RequestWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    request_type = _type(data.get('request_type_id'))
    if request_type is None:
        return Response({'error': '工单类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.create_request(
            request_type=request_type, summary=data.get('summary', ''),
            description=data.get('description', ''),
            priority=data.get('priority', Request.Priority.NORMAL),
            requester=_user(data.get('requester_id')) or request.user,
            assigned_to=_user(data.get('assigned_to_id')),
            partner=_partner(data.get('partner_id')), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:view')
def ticket_detail(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(RequestSerializer(ticket).data)
    if not _has(request, 'request:ticket:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = RequestWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'request_type_id' in data:
        data['request_type'] = _type(data.pop('request_type_id'))
    if 'partner_id' in data:
        data['partner'] = _partner(data.pop('partner_id'))
    data.pop('requester_id', None)
    data.pop('assigned_to_id', None)
    try:
        ticket = services.update_request(ticket, **data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_assign(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequestAssignWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        ticket = services.assign_request(
            ticket, _user(serializer.validated_data.get('assigned_to_id')),
            operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:view')
def ticket_updates(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(RequestUpdateSerializer(
            ticket.updates.order_by('id'), many=True).data)
    if not _has(request, 'request:ticket:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = RequestUpdateWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        row = services.add_update(
            ticket, data['body'], is_internal=data.get('is_internal', False),
            operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestUpdateSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_resolve(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.resolve_request(
            ticket, body=request.data.get('body', ''), operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_close(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.close_request(ticket, operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_cancel(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.cancel_request(
            ticket, reason=request.data.get('reason', ''), operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:escalate')
def ticket_escalate(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequestEscalateWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        ticket = services.escalate_request(
            ticket, data.get('reason') or 'SLA 超时',
            escalated_to=_user(data.get('escalated_to_id')),
            operator=request.user, level=data.get('level'),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:create')
def ticket_from_email(request):
    serializer = RequestFromEmailSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    request_type = _type(data.get('request_type_id'))
    if data.get('request_type_id') and request_type is None:
        return Response({'error': '工单类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket, created = services.create_from_email(
            subject=data['subject'], body=data.get('body', ''),
            sender=data.get('sender', ''), message_id=data.get('message_id', ''),
            request_type=request_type, partner=_partner(data.get('partner_id')),
            requester=_user(data.get('requester_id')),
            priority=data.get('priority', Request.Priority.NORMAL),
            operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(
        RequestSerializer(ticket).data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:create')
def ticket_from_aftersale(request):
    serializer = RequestFromAftersaleSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    aftersale = _aftersale(data['aftersale_id'])
    if aftersale is None:
        return Response({'error': '售后单不存在'}, status=status.HTTP_404_NOT_FOUND)
    request_type = _type(data.get('request_type_id'))
    if data.get('request_type_id') and request_type is None:
        return Response({'error': '工单类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    existed = Request.objects.filter(aftersale=aftersale).exists()
    try:
        ticket = services.create_from_aftersale(
            aftersale, request_type=request_type, operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(
        RequestSerializer(ticket).data,
        status=status.HTTP_200_OK if existed else status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_link_aftersale(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequestLinkAftersaleSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    aftersale = _aftersale(serializer.validated_data['aftersale_id'])
    if aftersale is None:
        return Response({'error': '售后单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.link_aftersale(ticket, aftersale)
    except ValueError as exc:
        return _action_error(exc)
    return Response(RequestSerializer(ticket).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:manage')
def ticket_to_aftersale(request, pk):
    ticket = _request(pk)
    if ticket is None:
        return Response({'error': '工单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequestToAftersaleSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    order = _order(data['order_id'])
    if order is None:
        return Response({'error': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        aftersale = services.create_aftersale_from_request(
            ticket, order, aftersale_type=data.get('type', 'only_refund'),
            amount=data['amount'], reason=data.get('reason', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    ticket.refresh_from_db()
    return Response({
        'aftersale': aftersale.pk,
        'aftersale_type': aftersale.type,
        'amount': str(aftersale.amount),
        'status': aftersale.status,
        'ticket': RequestSerializer(ticket).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:escalate')
def ticket_sla_scan(request):
    count = services.process_escalations()
    return Response({'escalated': count})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('request:ticket:view')
def ticket_stats(request):
    return Response(services.ticket_stats())
