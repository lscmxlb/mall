"""告警 API（M4-13）。"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import Alert, AlertRecipient, AlertRule
from .serializers import (
    AlertRuleSerializer,
    AlertRuleWriteSerializer,
    AlertSerializer,
    RecipientSerializer,
    RecipientWriteSerializer,
)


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


def _obj(model, pk):
    return model.objects.filter(pk=pk).first() if pk else None


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:view')
def rule_list(request):
    qs = AlertRule.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), AlertRuleSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:manage')
def rule_create(request):
    serializer = AlertRuleWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        sql = services.validate_sql(data.get('sql_text', ''))
    except ValueError as exc:
        return _action_error(exc)
    code = (data.get('code') or '').strip().upper()
    if not code or not (data.get('name') or '').strip():
        return Response({'error': '规则编码与名称不能为空'},
                        status=status.HTTP_400_BAD_REQUEST)
    rule, _ = AlertRule.objects.update_or_create(
        code=code,
        defaults={
            'name': data['name'].strip()[:200],
            'description': data.get('description', '')[:300],
            'sql_text': sql,
            'severity': data.get('severity', AlertRule.Severity.WARNING),
            'message_template': data.get('message_template', '')[:300],
            'dedup_minutes': data.get('dedup_minutes', 60),
            'is_active': True,
        },
    )
    return Response(AlertRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:view')
def rule_detail(request, pk):
    rule = _obj(AlertRule, pk)
    if rule is None:
        return Response({'error': '告警规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AlertRuleSerializer(rule).data)
    if not _has(request, 'alert:rule:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        rule.is_active = False
        rule.save(update_fields=['is_active'])
        return Response({'ok': True})
    serializer = AlertRuleWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    data.pop('code', None)
    if 'sql_text' in data:
        try:
            data['sql_text'] = services.validate_sql(data['sql_text'])
        except ValueError as exc:
            return _action_error(exc)
    for key, value in data.items():
        setattr(rule, key, value)
    rule.save()
    return Response(AlertRuleSerializer(rule).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:manage')
def rule_run(request, pk):
    rule = _obj(AlertRule, pk)
    if rule is None:
        return Response({'error': '告警规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        alert = services.run_rule(rule)
    except ValueError as exc:
        return _action_error(exc)
    return Response({
        'alert': AlertSerializer(alert).data if alert else None,
        'last_count': rule.last_count,
    })


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:view')
def rule_recipients(request, pk):
    rule = _obj(AlertRule, pk)
    if rule is None:
        return Response({'error': '告警规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'POST':
        if not _has(request, 'alert:rule:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        serializer = RecipientWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        from django.contrib.auth import get_user_model

        user = None
        if data.get('user_id'):
            user = get_user_model().objects.filter(pk=data['user_id']).first()
            if user is None:
                return Response({'error': '用户不存在'},
                                status=status.HTTP_404_NOT_FOUND)
        try:
            recipient = services.add_recipient(
                rule, channel=data.get('channel', AlertRecipient.Channel.WEB),
                user=user, target=data.get('target', ''))
        except ValueError as exc:
            return _action_error(exc)
        return Response(RecipientSerializer(recipient).data,
                        status=status.HTTP_201_CREATED)
    return Response(RecipientSerializer(rule.recipients.all(), many=True).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:manage')
def recipient_delete(request, pk):
    recipient = _obj(AlertRecipient, pk)
    if recipient is None:
        return Response({'error': '接收人不存在'}, status=status.HTTP_404_NOT_FOUND)
    recipient.delete()
    return Response({'ok': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:alert:view')
def alert_list(request):
    qs = Alert.objects.select_related('rule', 'acknowledged_by')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('severity'):
        qs = qs.filter(severity=request.GET['severity'])
    if request.GET.get('rule'):
        qs = qs.filter(rule_id=request.GET['rule'])
    return _paginate(request, qs.order_by('-triggered_at', '-id'), AlertSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:alert:handle')
def alert_acknowledge(request, pk):
    alert = _obj(Alert, pk)
    if alert is None:
        return Response({'error': '告警不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.acknowledge_alert(alert, request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(AlertSerializer(alert).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:alert:handle')
def alert_close(request, pk):
    alert = _obj(Alert, pk)
    if alert is None:
        return Response({'error': '告警不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.close_alert(alert, request.user)
    return Response(AlertSerializer(alert).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:rule:manage')
def alert_run_all(request):
    try:
        count = services.run_all_rules()
    except ValueError as exc:
        return _action_error(exc)
    return Response({'triggered': count})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('alert:alert:view')
def alert_stats(request):
    return Response(services.alert_stats())
