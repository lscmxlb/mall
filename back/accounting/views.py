"""财务会计主数据 REST 接口（spec §5.2）：科目 / 会计方案 / 期间。"""
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import (
    Account,
    AcctSchema,
    Budget,
    BudgetAlert,
    Distribution,
    Period,
    PeriodControl,
    SchemaDefaultAccount,
)
from .serializers import (
    AccountSerializer,
    AcctSchemaSerializer,
    BudgetAlertSerializer,
    BudgetSerializer,
    DistributionSerializer,
    InvoiceSerializer,
    JournalBatchSerializer,
    JournalSerializer,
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
    standard = request.query_params.get('standard')
    if standard:
        qs = qs.filter(standard=standard)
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
    purpose = request.query_params.get('purpose')
    if purpose:
        qs = qs.filter(purpose=purpose)
    standard = request.query_params.get('standard')
    if standard:
        qs = qs.filter(standard=standard)
    data = AcctSchemaSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:create')
def schema_create(request):
    from . import coa

    serializer = AcctSchemaSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    schema = serializer.save()
    try:
        coa.apply_standard(schema)
    except ValueError:
        pass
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
        elif account.standard != schema.standard:
            errors[key] = f'科目不属于本账套准则（{schema.get_standard_display()}）'
    if errors:
        return _bad_request({'defaults': errors})

    for key, account_id in payload.items():
        SchemaDefaultAccount.objects.update_or_create(
            schema=schema, key=key, defaults={'account_id': account_id},
        )
    rows = SchemaDefaultAccount.objects.select_related('account').filter(schema=schema)
    return Response({'results': SchemaDefaultAccountSerializer(rows, many=True).data})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:update')
def schema_bootstrap(request, pk):
    """按账套准则落位科目表并写入默认科目（幂等，可重复调用）。"""
    from . import coa

    schema = AcctSchema.objects.filter(pk=pk).first()
    if schema is None:
        return Response({'error': '会计方案不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        result = coa.apply_standard(schema)
    except ValueError as exc:
        return _json_error(exc)
    result.update({'schema': schema.id, 'schema_name': schema.name})
    return Response(result)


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


# ---------------------------------------------------------------- 手工凭证


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:view')
def journal_list(request):
    from .models import Journal

    qs = Journal.objects.select_related(
        'schema', 'currency', 'batch', 'period', 'created_by', 'copied_from',
    ).prefetch_related('lines')
    doc_status = request.query_params.get('doc_status')
    if doc_status:
        qs = qs.filter(doc_status=doc_status)
    posted = request.query_params.get('posted')
    if posted:
        qs = qs.filter(posted=posted)
    schema = request.query_params.get('schema')
    if schema:
        qs = qs.filter(schema_id=schema)
    date_from = request.query_params.get('date_from')
    if date_from:
        qs = qs.filter(doc_date__gte=date_from)
    date_to = request.query_params.get('date_to')
    if date_to:
        qs = qs.filter(doc_date__lte=date_to)
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(doc_no__icontains=search) | Q(description__icontains=search))
    data = JournalSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:create')
def journal_create(request):
    from roles.services import user_org_id

    from .models import Journal

    payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
    if not payload.get('org'):
        payload['org'] = user_org_id(request.user)
    serializer = JournalSerializer(data=payload)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    journal = serializer.save(created_by=request.user)
    journal = Journal.objects.select_related(
        'schema', 'currency', 'batch', 'period', 'created_by', 'copied_from',
    ).prefetch_related('lines').get(pk=journal.pk)
    return Response(JournalSerializer(journal).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:view')
def journal_detail(request, pk):
    from common_doc.doc_status import DocStatus

    from .models import Journal

    journal = Journal.objects.select_related(
        'schema', 'currency', 'batch', 'period', 'created_by', 'copied_from',
    ).prefetch_related('lines').filter(pk=pk).first()
    if journal is None:
        return Response({'error': '凭证不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(JournalSerializer(journal).data)
    if request.method == 'DELETE':
        if not _has_key(request.user, 'accounting:journal:delete'):
            return Response(
                {'detail': '权限不足：accounting:journal:delete'}, status=status.HTTP_403_FORBIDDEN,
            )
        if journal.doc_status != DocStatus.DRAFTED:
            return _bad_request({'error': '只有草稿凭证可以删除'})
        journal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if not _has_key(request.user, 'accounting:journal:update'):
        return Response(
            {'detail': '权限不足：accounting:journal:update'}, status=status.HTTP_403_FORBIDDEN,
        )
    serializer = JournalSerializer(journal, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    serializer.save()
    journal.refresh_from_db()
    return Response(JournalSerializer(journal).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:post')
def journal_action(request, pk):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action
    from common_doc.exceptions import DocActionError

    from .models import Journal

    journal = Journal.objects.filter(pk=pk).first()
    if journal is None:
        return Response({'error': '凭证不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        action = DocAction(request.data.get('action'))
    except ValueError:
        return _bad_request({'error': f'不支持的动作：{request.data.get("action")}'})
    try:
        apply_action(journal, action, operator=request.user)
    except DocActionError as exc:
        return Response(exc.as_dict(), status=status.HTTP_400_BAD_REQUEST)
    journal.refresh_from_db()
    return Response(JournalSerializer(journal).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:create')
def journal_copy(request, pk):
    """把主账套已过账凭证复制到税务/管理账套（幂等）。"""
    from . import multiledger
    from .models import Journal

    journal = Journal.objects.filter(pk=pk).first()
    if journal is None:
        return Response({'error': '凭证不存在'}, status=status.HTTP_404_NOT_FOUND)
    payload = request.data or {}
    schema_id = payload.get('schema') or payload.get('schema_id')
    target = AcctSchema.objects.filter(pk=schema_id).first()
    if target is None:
        return _bad_request({'error': '目标账套不存在'})
    post = payload.get('post')
    if isinstance(post, str):
        post = post.lower() in ('1', 'true', 'yes')
    try:
        copy, created = multiledger.copy_journal(
            journal, target, operator=request.user, post=bool(post),
        )
    except multiledger.LedgerError as exc:
        return _json_error(exc)
    copy = Journal.objects.select_related(
        'schema', 'currency', 'batch', 'period', 'created_by', 'copied_from',
    ).prefetch_related('lines').get(pk=copy.pk)
    return Response(
        {'created': created, 'journal': JournalSerializer(copy).data},
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:post')
def journal_repost(request, pk):
    from common_doc.doc_status import DocStatus

    from . import posting
    from .models import Journal

    journal = Journal.objects.filter(pk=pk).first()
    if journal is None:
        return Response({'error': '凭证不存在'}, status=status.HTTP_404_NOT_FOUND)
    if journal.doc_status not in (DocStatus.COMPLETED, DocStatus.CLOSED):
        return _bad_request({'error': '只有已完成凭证可以重过账'})
    try:
        posting.repost_journal(journal)
    except services.AccountingError as exc:
        return _json_error(exc)
    journal.refresh_from_db()
    return Response(JournalSerializer(journal).data)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:view')
def journal_batch_list(request):
    from .models import JournalBatch

    qs = JournalBatch.objects.all()
    data = JournalBatchSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:journal:create')
def journal_batch_create(request):
    from core.services import NumberRuleError, next_number

    from .models import JournalBatch

    serializer = JournalBatchSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    try:
        doc_no = next_number('journal_batch')
    except NumberRuleError as exc:
        return _json_error(exc)
    batch = serializer.save(doc_no=doc_no)
    return Response(JournalBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------- 进销发票


def _invoice_queryset():
    from .models import Invoice

    return Invoice.objects.select_related(
        'schema', 'currency', 'partner', 'period', 'created_by',
    ).prefetch_related('lines')


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:invoice:view')
def invoice_list(request):
    qs = _invoice_queryset()
    for field in ('direction', 'doc_status', 'posted', 'partner'):
        value = request.query_params.get(field)
        if value:
            qs = qs.filter(**{field: value})
    date_from = request.query_params.get('date_from')
    if date_from:
        qs = qs.filter(doc_date__gte=date_from)
    date_to = request.query_params.get('date_to')
    if date_to:
        qs = qs.filter(doc_date__lte=date_to)
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(doc_no__icontains=search) | Q(description__icontains=search))
    data = InvoiceSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:invoice:create')
def invoice_create(request):
    from roles.services import user_org_id

    from .models import Invoice

    payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
    if not payload.get('org'):
        payload['org'] = user_org_id(request.user)
    serializer = InvoiceSerializer(data=payload)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    invoice = serializer.save(created_by=request.user)
    invoice = _invoice_queryset().get(pk=invoice.pk)
    return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:invoice:view')
def invoice_detail(request, pk):
    from common_doc.doc_status import DocStatus

    invoice = _invoice_queryset().filter(pk=pk).first()
    if invoice is None:
        return Response({'error': '发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(InvoiceSerializer(invoice).data)
    if request.method == 'DELETE':
        if not _has_key(request.user, 'accounting:invoice:delete'):
            return Response(
                {'detail': '权限不足：accounting:invoice:delete'}, status=status.HTTP_403_FORBIDDEN,
            )
        if invoice.doc_status != DocStatus.DRAFTED:
            return _bad_request({'error': '只有草稿发票可以删除'})
        invoice.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if not _has_key(request.user, 'accounting:invoice:update'):
        return Response(
            {'detail': '权限不足：accounting:invoice:update'}, status=status.HTTP_403_FORBIDDEN,
        )
    serializer = InvoiceSerializer(invoice, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    serializer.save()
    invoice.refresh_from_db()
    return Response(InvoiceSerializer(invoice).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:invoice:post')
def invoice_action(request, pk):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action
    from common_doc.exceptions import DocActionError

    from .models import Invoice

    invoice = Invoice.objects.filter(pk=pk).first()
    if invoice is None:
        return Response({'error': '发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        action = DocAction(request.data.get('action'))
    except ValueError:
        return _bad_request({'error': f'不支持的动作：{request.data.get("action")}'})
    try:
        apply_action(invoice, action, operator=request.user)
    except DocActionError as exc:
        return Response(exc.as_dict(), status=status.HTTP_400_BAD_REQUEST)
    invoice.refresh_from_db()
    return Response(InvoiceSerializer(invoice).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:invoice:post')
def invoice_repost(request, pk):
    from common_doc.doc_status import DocStatus

    from . import posting
    from .models import Invoice

    invoice = Invoice.objects.filter(pk=pk).first()
    if invoice is None:
        return Response({'error': '发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    if invoice.doc_status not in (DocStatus.COMPLETED, DocStatus.CLOSED):
        return _bad_request({'error': '只有已完成发票可以重过账'})
    try:
        posting.repost_invoice(invoice)
    except services.AccountingError as exc:
        return _json_error(exc)
    invoice.refresh_from_db()
    return Response(InvoiceSerializer(invoice).data)


# ---------------------------------------------------------------- 总账/明细账


def _ledger_context(request):
    from datetime import date

    from .models import Account, AcctSchema, Period

    schema_id = request.query_params.get('schema')
    if schema_id:
        schema = AcctSchema.objects.filter(pk=schema_id).first()
        if schema is None:
            raise services.AccountingError('会计方案不存在')
    else:
        schema = services.default_schema()

    date_from = date_to = None
    period_id = request.query_params.get('period')
    if period_id:
        period = Period.objects.filter(pk=period_id).first()
        if period is None:
            raise services.AccountingError('会计期间不存在')
        date_from, date_to = period.start_date, period.end_date
    for name in ('date_from', 'date_to'):
        raw = (request.query_params.get(name) or '').strip()
        if not raw:
            continue
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            raise services.AccountingError(f'{name} 日期格式应为 YYYY-MM-DD')
        if name == 'date_from':
            date_from = parsed
        else:
            date_to = parsed

    def _int_param(name):
        raw = request.query_params.get(name)
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            raise services.AccountingError(f'{name} 必须是整数 ID')

    account = None
    account_id = _int_param('account')
    if account_id is not None:
        account = Account.objects.filter(pk=account_id).first()
        if account is None:
            raise services.AccountingError('科目不存在')
    return {
        'schema': schema,
        'date_from': date_from,
        'date_to': date_to,
        'org': _int_param('org'),
        'partner': _int_param('partner'),
        'product': _int_param('product'),
        'posting_type': request.query_params.get('posting_type') or None,
        'account': account,
        'account_code': (request.query_params.get('account_code') or '').strip() or None,
    }


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:ledger:view')
def ledger_summary(request):
    from . import ledger

    try:
        ctx = _ledger_context(request)
    except services.AccountingError as exc:
        return _json_error(exc)
    try:
        rows = ledger.ledger_summary(
            ctx.pop('schema'), include_zero=request.query_params.get('include_zero') in ('1', 'true'),
            **ctx,
        )
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response({'results': rows, 'count': len(rows)})


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:ledger:view')
def ledger_detail(request):
    from . import ledger

    try:
        ctx = _ledger_context(request)
    except services.AccountingError as exc:
        return _json_error(exc)
    try:
        limit = int(request.query_params.get('limit') or 1000)
    except ValueError:
        return _bad_request({'error': 'limit 必须是整数'})
    limit = max(1, min(limit, 5000))
    schema = ctx.pop('schema')
    rows, total = ledger.ledger_lines(schema, limit=limit, **ctx)
    return Response({'results': rows, 'count': total, 'limit': limit})


# ---------------------------------------------------------------- 财务报表 / 结账


def _report_org(request):
    value = request.query_params.get('org')
    if not value:
        return None
    from roles.models import Org

    org = Org.objects.filter(pk=value).first()
    if org is None:
        raise services.AccountingError('组织不存在')
    return org


def _parse_report_date(value):
    from datetime import date

    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise services.AccountingError(f'日期格式不正确：{value}') from exc


def _report_range(request):
    """报表区间：优先 year/period_no，其次 date_from/date_to，默认本年至今。"""
    from datetime import date

    year = request.query_params.get('year')
    period_no = request.query_params.get('period_no')
    if year:
        try:
            year = int(year)
        except (TypeError, ValueError) as exc:
            raise services.AccountingError('year 必须是整数') from exc
        if period_no:
            try:
                period_no = int(period_no)
            except (TypeError, ValueError) as exc:
                raise services.AccountingError('period_no 必须是整数') from exc
            period = Period.objects.filter(year=year, period_no=period_no).first()
            if period is None:
                raise services.AccountingError(f'{year}-{period_no:02d} 期间不存在')
            return period.start_date, period.end_date, period
        return date(year, 1, 1), date(year, 12, 31), None
    date_from = request.query_params.get('date_from')
    date_to = request.query_params.get('date_to')
    if date_from or date_to:
        start = _parse_report_date(date_from) if date_from else None
        end = _parse_report_date(date_to) if date_to else date.today()
        if start is not None and start > end:
            raise services.AccountingError('date_from 不能晚于 date_to')
        return start, end, None
    today = date.today()
    return date(today.year, 1, 1), today, None


def _report_schema(request):
    """报表账套：?schema=<id> 切换税务/管理账套，缺省为主账套。"""
    schema_id = request.query_params.get('schema')
    if schema_id:
        schema = AcctSchema.objects.filter(pk=schema_id).first()
        if schema is None:
            raise services.AccountingError('会计方案不存在')
        return schema
    return services.default_schema()


def _schema_meta(schema):
    return {
        'schema': schema.name,
        'schema_id': schema.id,
        'schema_purpose': schema.purpose,
        'schema_standard': schema.standard,
    }


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:report:view')
def report_trial_balance(request):
    from . import reports

    try:
        schema = _report_schema(request)
        date_from, date_to, period = _report_range(request)
        org = _report_org(request)
        data = reports.trial_balance(
            schema, date_from=date_from, date_to=date_to, org=org,
        )
    except services.AccountingError as exc:
        return _json_error(exc)
    data.update(_schema_meta(schema))
    data.update({'period': str(period) if period else None})
    return Response(data)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:report:view')
def report_balance_sheet(request):
    from . import reports

    try:
        schema = _report_schema(request)
        as_of = request.query_params.get('as_of')
        if as_of:
            as_of = _parse_report_date(as_of)
        else:
            _start, as_of, _period = _report_range(request)
        org = _report_org(request)
        data = reports.balance_sheet(schema, as_of, org=org)
    except services.AccountingError as exc:
        return _json_error(exc)
    data.update(_schema_meta(schema))
    return Response(data)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:report:view')
def report_income_statement(request):
    from . import reports

    try:
        schema = _report_schema(request)
        date_from, date_to, period = _report_range(request)
        org = _report_org(request)
        data = reports.income_statement(
            schema, date_from=date_from, date_to=date_to, org=org,
        )
    except services.AccountingError as exc:
        return _json_error(exc)
    data.update(_schema_meta(schema))
    data.update({'period': str(period) if period else None})
    return Response(data)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:report:view')
def report_cash_flow(request):
    from . import reports

    try:
        schema = _report_schema(request)
        date_from, date_to, period = _report_range(request)
        org = _report_org(request)
        data = reports.cash_flow(
            schema, date_from=date_from, date_to=date_to, org=org,
        )
    except (services.AccountingError, ValueError) as exc:
        return _json_error(exc)
    data.update(_schema_meta(schema))
    data.update({'period': str(period) if period else None})
    return Response(data)


def _cash_item_payload(item):
    return {
        'id': item.id,
        'code': item.code,
        'name': item.name,
        'activity': item.activity,
        'activity_display': item.get_activity_display(),
        'direction': item.direction,
        'direction_display': item.get_direction_display(),
        'sort_order': item.sort_order,
        'is_active': item.is_active,
    }


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:view')
def cash_flow_items(request):
    from .models import CashFlowItem

    rows = CashFlowItem.objects.filter(is_active=True)
    return Response({'results': [_cash_item_payload(item) for item in rows]})


@api_view(['GET', 'PUT'])
@authentication_classes(AUTH)
@require_permission('accounting:schema:view')
def cash_flow_mappings(request):
    """科目→现金流项目映射：GET 列表，PUT 批量维护借方/贷方项目。"""
    from django.db import transaction as db_transaction

    from .models import CashFlowAccountMap, CashFlowItem

    if request.method == 'PUT':
        if not _has_key(request.user, 'accounting:schema:update'):
            return Response(
                {'detail': '权限不足：accounting:schema:update'},
                status=status.HTTP_403_FORBIDDEN,
            )
        entries = request.data.get('items') or []
        if not isinstance(entries, list):
            return _bad_request({'error': 'items 必须是数组'})
        valid_items = {item.id: item for item in CashFlowItem.objects.all()}
        updated = 0
        with db_transaction.atomic():
            for entry in entries:
                account = Account.objects.filter(pk=entry.get('account_id')).first()
                if account is None:
                    return _bad_request({'error': f"科目不存在：{entry.get('account_id')}"})
                debit_id = entry.get('debit_item') or None
                credit_id = entry.get('credit_item') or None
                for item_id in (debit_id, credit_id):
                    if item_id is not None and item_id not in valid_items:
                        return _bad_request({'error': f'现金流项目不存在：{item_id}'})
                CashFlowAccountMap.objects.update_or_create(
                    account=account,
                    defaults={'debit_item_id': debit_id, 'credit_item_id': credit_id},
                )
                updated += 1
        return Response({'ok': True, 'updated': updated})

    qs = Account.objects.filter(is_summary=False).order_by('code')
    search = (request.query_params.get('q') or '').strip()
    if search:
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
    maps = {
        m.account_id: m
        for m in CashFlowAccountMap.objects.select_related('debit_item', 'credit_item')
    }
    results = []
    for account in qs:
        mapping = maps.get(account.id)
        results.append({
            'account_id': account.id,
            'code': account.code,
            'name': account.name,
            'account_type': account.account_type,
            'account_type_display': account.get_account_type_display(),
            'debit_item': mapping.debit_item_id if mapping else None,
            'credit_item': mapping.credit_item_id if mapping else None,
            'debit_item_code': mapping.debit_item.code if mapping and mapping.debit_item_id else '',
            'credit_item_code': mapping.credit_item.code if mapping and mapping.credit_item_id else '',
        })
    return Response({'results': results})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:period:close')
def period_close_with_checks(request, pk):
    from . import closing

    period = Period.objects.filter(pk=pk).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        result = closing.close_period_with_checks(period, operator=request.user)
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response(result)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:period:close')
def year_end_close(request):
    from . import closing

    try:
        year = int(request.data.get('year'))
    except (TypeError, ValueError):
        return _bad_request({'error': 'year 必须是整数'})
    try:
        result = closing.year_end_close(year, operator=request.user)
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response(result)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:fx:revalue')
def fx_revaluation(request, pk):
    """期末调汇：dry_run=true 只试算；否则重建本期 `[调汇]` 凭证。"""
    from . import fx_revaluation as fx

    period = Period.objects.filter(pk=pk).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=status.HTTP_404_NOT_FOUND)
    dry_run = request.data.get('dry_run')
    if isinstance(dry_run, str):
        dry_run = dry_run.lower() in ('1', 'true', 'yes')
    try:
        result = fx.revalue_period(period, operator=request.user, dry_run=bool(dry_run))
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response(result)


# ---------------------------------------------------------------- 预算


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:view')
def budget_list(request):
    qs = Budget.objects.select_related('org', 'schema').all()
    year = request.query_params.get('year')
    if year:
        qs = qs.filter(year=year)
    status_value = request.query_params.get('status')
    if status_value:
        qs = qs.filter(status=status_value)
    org_id = request.query_params.get('org')
    if org_id:
        qs = qs.filter(org_id=org_id)
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
    data = BudgetSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:manage')
def budget_create(request):
    serializer = BudgetSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    budget = serializer.save(created_by=request.user)
    return Response(BudgetSerializer(budget).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:view')
def budget_detail(request, pk):
    budget = Budget.objects.select_related('org', 'schema').filter(pk=pk).first()
    if budget is None:
        return Response({'error': '预算不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(BudgetSerializer(budget).data)
    if not _has_key(request.user, 'accounting:budget:manage'):
        return Response(
            {'detail': '权限不足：accounting:budget:manage'},
            status=status.HTTP_403_FORBIDDEN,
        )
    if request.method == 'DELETE':
        if budget.status == Budget.Status.ACTIVE:
            return _bad_request({'error': '启用中的预算不能删除，请先关闭'})
        budget.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = BudgetSerializer(
        budget, data=request.data, partial=request.method == 'PATCH',
    )
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    return Response(BudgetSerializer(serializer.save()).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:manage')
def budget_action(request, pk):
    budget = Budget.objects.select_related('org', 'schema').filter(pk=pk).first()
    if budget is None:
        return Response({'error': '预算不存在'}, status=status.HTTP_404_NOT_FOUND)
    action = request.data.get('action')
    if action == 'activate':
        if not budget.lines.exists():
            return _bad_request({'error': '预算没有明细，不能启用'})
        budget.status = Budget.Status.ACTIVE
    elif action == 'close':
        budget.status = Budget.Status.CLOSED
    elif action == 'reopen':
        budget.status = Budget.Status.DRAFT
    else:
        return _bad_request({'error': f'不支持的动作：{action}'})
    budget.save(update_fields=['status', 'updated_at'])
    return Response(BudgetSerializer(budget).data)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:view')
def budget_execution(request, pk):
    from . import budget as budget_service

    budget = Budget.objects.select_related('org', 'schema').filter(pk=pk).first()
    if budget is None:
        return Response({'error': '预算不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(budget_service.execution(budget))


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:budget:view')
def budget_alerts(request, pk):
    budget = Budget.objects.filter(pk=pk).first()
    if budget is None:
        return Response({'error': '预算不存在'}, status=status.HTTP_404_NOT_FOUND)
    qs = BudgetAlert.objects.select_related('account', 'budget').filter(budget=budget)
    limit = request.query_params.get('limit')
    if limit:
        try:
            qs = qs[:max(1, min(int(limit), 200))]
        except (TypeError, ValueError):
            return _bad_request({'error': 'limit 必须是整数'})
    data = BudgetAlertSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


# ---------------------------------------------------------------- 费用分摊


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('accounting:distribution:view')
def distribution_list(request):
    qs = Distribution.objects.select_related(
        'source_account', 'org', 'journal',
    ).prefetch_related('lines')
    status_value = request.query_params.get('status')
    if status_value:
        qs = qs.filter(status=status_value)
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
    data = DistributionSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:distribution:manage')
def distribution_create(request):
    serializer = DistributionSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    distribution = serializer.save(created_by=request.user)
    return Response(
        DistributionSerializer(distribution).data, status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes(AUTH)
@require_permission('accounting:distribution:view')
def distribution_detail(request, pk):
    distribution = Distribution.objects.select_related(
        'source_account', 'org', 'journal',
    ).prefetch_related('lines').filter(pk=pk).first()
    if distribution is None:
        return Response({'error': '分摊单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(DistributionSerializer(distribution).data)
    if not _has_key(request.user, 'accounting:distribution:manage'):
        return Response(
            {'detail': '权限不足：accounting:distribution:manage'},
            status=status.HTTP_403_FORBIDDEN,
        )
    from . import distribution as distribution_service

    if request.method == 'DELETE':
        distribution_service.reset_distribution(distribution)
        distribution.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if distribution.status == Distribution.Status.EXECUTED:
        distribution_service.reset_distribution(distribution)
        distribution.refresh_from_db()
    serializer = DistributionSerializer(
        distribution, data=request.data, partial=request.method == 'PATCH',
    )
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    return Response(DistributionSerializer(serializer.save()).data)


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('accounting:distribution:view')
def distribution_action(request, pk):
    from . import distribution as distribution_service

    distribution = Distribution.objects.filter(pk=pk).first()
    if distribution is None:
        return Response({'error': '分摊单不存在'}, status=status.HTTP_404_NOT_FOUND)
    action = request.data.get('action')
    try:
        if action == 'execute':
            if not _has_key(request.user, 'accounting:distribution:run'):
                return Response(
                    {'detail': '权限不足：accounting:distribution:run'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            result = distribution_service.execute_distribution(
                distribution, operator=request.user,
            )
        elif action == 'reset':
            if not _has_key(request.user, 'accounting:distribution:manage'):
                return Response(
                    {'detail': '权限不足：accounting:distribution:manage'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            result = distribution_service.reset_distribution(distribution)
        else:
            return _bad_request({'error': f'不支持的动作：{action}'})
    except services.AccountingError as exc:
        return _json_error(exc)
    return Response(result)
