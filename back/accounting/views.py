"""财务会计主数据 REST 接口（spec §5.2）：科目 / 会计方案 / 期间。"""
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import Account, AcctSchema, Period, PeriodControl, SchemaDefaultAccount
from .serializers import (
    AccountSerializer,
    AcctSchemaSerializer,
    PeriodSerializer,
    SchemaDefaultAccountSerializer,
)

AUTH = [TokenAuthentication, SessionAuthentication]
VALID_SCHEMA_KEYS = {choice[0] for choice in SchemaDefaultAccount.Key.choices}


def _bad_request(payload):
    return Response(payload, status=status.HTTP_400_BAD_REQUEST)


def _json_error(exc):
    return _bad_request({'error': str(exc)})


# ---------------------------------------------------------------- 科目


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:account:view')
def account_list(request):
    qs = Account.objects.select_related('parent').all()
    account_type = request.query_params.get('account_type')
    if account_type:
        qs = qs.filter(account_type=account_type)
    is_active = request.query_params.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
    if request.query_params.get('tree') in ('1', 'true'):
        return Response({'results': services.account_tree(qs), 'count': qs.count()})
    data = AccountSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:account:create')
def account_create(request):
    serializer = AccountSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    account = serializer.save()
    return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:account:view')
def account_detail(request, pk):
    account = Account.objects.select_related('parent').filter(pk=pk).first()
    if account is None:
        return Response({'error': '科目不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AccountSerializer(account).data)
    if request.method == 'DELETE':
        if not _has_key(request.user, 'accounting:account:delete'):
            return Response(
                {'detail': '权限不足：accounting:account:delete'}, status=status.HTTP_403_FORBIDDEN,
            )
        if account.children.exists():
            return _bad_request({'error': '存在下级科目，不能删除'})
        if account.schema_defaults.exists():
            return _bad_request({'error': '科目已被会计方案默认科目引用，不能删除'})
        account.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    perm = 'accounting:account:update'
    if not _has_key(request.user, perm):
        return Response({'detail': f'权限不足：{perm}'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AccountSerializer(account, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    account = serializer.save()
    return Response(AccountSerializer(account).data)


def _has_key(user, key):
    from roles.services import has_permission
    return has_permission(user, key)


# ---------------------------------------------------------------- 会计方案


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:view')
def schema_list(request):
    qs = AcctSchema.objects.select_related('currency').all()
    is_active = request.query_params.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    data = AcctSchemaSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:create')
def schema_create(request):
    serializer = AcctSchemaSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    schema = serializer.save()
    return Response(AcctSchemaSerializer(schema).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:view')
def schema_detail(request, pk):
    schema = AcctSchema.objects.select_related('currency').filter(pk=pk).first()
    if schema is None:
        return Response({'error': '会计方案不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AcctSchemaSerializer(schema).data)
    if request.method == 'DELETE':
        if not _has_key(request.user, 'accounting:schema:delete'):
            return Response({'detail': '权限不足：accounting:schema:delete'}, status=status.HTTP_403_FORBIDDEN)
        if schema.is_default:
            return _bad_request({'error': '主账套不能删除，请先切换主账套'})
        schema.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if not _has_key(request.user, 'accounting:schema:update'):
        return Response(
            {'detail': '权限不足：accounting:schema:update'}, status=status.HTTP_403_FORBIDDEN,
        )
    serializer = AcctSchemaSerializer(schema, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    schema = serializer.save()
    return Response(AcctSchemaSerializer(schema).data)


@api_view(['GET', 'PUT'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:view')
def schema_defaults(request, pk):
    schema = AcctSchema.objects.filter(pk=pk).first()
    if schema is None:
        return Response({'error': '会计方案不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        rows = SchemaDefaultAccount.objects.select_related('account').filter(schema=schema)
        return Response({'results': SchemaDefaultAccountSerializer(rows, many=True).data})

    if not _has_key(request.user, 'accounting:schema:update'):
        return Response(
            {'detail': '权限不足：accounting:schema:update'}, status=status.HTTP_403_FORBIDDEN,
        )
    payload = request.data.get('defaults')
    if not isinstance(payload, dict):
        return _bad_request({'error': 'defaults 必须是 {用途: 科目ID} 对象'})
    unknown = set(payload) - VALID_SCHEMA_KEYS
    if unknown:
        return _bad_request({'error': f'不支持的科目用途：{", ".join(sorted(unknown))}'})

    accounts = {a.id: a for a in Account.objects.filter(id__in=payload.values())}
    errors = {}
    for key, account_id in payload.items():
        account = accounts.get(account_id)
        if account is None:
            errors[key] = '科目不存在'
        elif account.is_summary:
            errors[key] = '汇总科目不能用于过账'
        elif not account.is_active:
            errors[key] = '科目未启用'
    if errors:
        return _bad_request({'defaults': errors})

    for key, account_id in payload.items():
        SchemaDefaultAccount.objects.update_or_create(
            schema=schema, key=key, defaults={'account_id': account_id},
        )
    rows = SchemaDefaultAccount.objects.select_related('account').filter(schema=schema)
    return Response({'results': SchemaDefaultAccountSerializer(rows, many=True).data})


# ---------------------------------------------------------------- 会计期间


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:period:view')
def period_list(request):
    qs = Period.objects.prefetch_related('controls').all()
    year = request.query_params.get('year')
    if year and str(year).isdigit():
        qs = qs.filter(year=int(year))
    status_value = request.query_params.get('status')
    if status_value:
        qs = qs.filter(status=status_value)
    data = PeriodSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:period:create')
def period_ensure_year(request):
    year = request.data.get('year') or timezone.localdate().year
    try:
        created = services.ensure_year_periods(int(year))
    except (services.AccountingError, ValueError) as exc:
        return _json_error(exc)
    return Response(
        {'year': int(year), 'created': len(created), 'periods': [p.period_no for p in created]},
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:period:view')
def period_detail(request, pk):
    period = Period.objects.prefetch_related('controls').filter(pk=pk).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PeriodSerializer(period).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:period:update')
def period_action(request, pk):
    period = Period.objects.filter(pk=pk).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=status.HTTP_404_NOT_FOUND)
    action = request.data.get('action')
    handlers = {
        'close': services.close_period,
        'reopen': services.reopen_period,
        'permanently_close': services.permanently_close_period,
    }
    handler = handlers.get(action)
    if handler is None:
        return _bad_request({'error': f'不支持的动作：{action}'})
    try:
        period = handler(period)
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response(PeriodSerializer(period).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:period:update')
def period_control_set(request, pk):
    period = Period.objects.filter(pk=pk).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=status.HTTP_404_NOT_FOUND)
    doc_type = (request.data.get('doc_type') or '').strip()
    control_status = request.data.get('status')
    if not doc_type:
        return _bad_request({'error': 'doc_type 不能为空'})
    if control_status not in ('open', 'closed'):
        return _bad_request({'error': 'status 只能是 open / closed'})
    control, _ = PeriodControl.objects.update_or_create(
        period=period, doc_type=doc_type, defaults={'status': control_status},
    )
    return Response({'id': control.id, 'doc_type': control.doc_type, 'status': control.status})
