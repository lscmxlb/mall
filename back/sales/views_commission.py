"""M3-6 销售员佣金 API：规则维护与佣金单（计算/生成应付/取消）。"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from content.models import Category
from roles.permissions import require_permission

from . import commission_services as services
from .commission_services import ensure_salesperson_partner  # noqa: F401  (对外可复用)
from .models import CommissionRule, CommissionRun
from .serializers_commission import (
    CommissionRuleSerializer,
    CommissionRuleWriteSerializer,
    CommissionRunListSerializer,
    CommissionRunSerializer,
    CommissionRunWriteSerializer,
)

User = get_user_model()


def _get_rule(pk):
    return CommissionRule.objects.filter(pk=pk).first()


def _get_run(pk, user):
    return CommissionRun.objects.for_user(user).filter(pk=pk).first()


def _resolve_user(pk):
    user = User.objects.filter(pk=pk).first()
    if user is None:
        return None, Response({'error': '销售员不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return user, None


def _resolve_category(pk):
    if pk is None:
        return None, None
    category = Category.objects.filter(pk=pk).first()
    if category is None:
        return None, Response({'error': '商品品类不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return category, None


# ---------------------------------------------------------------------------
# 佣金规则
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_rule:view')
def rule_list(request):
    qs = CommissionRule.objects.select_related('salesperson', 'category')
    basis = request.GET.get('basis')
    if basis:
        qs = qs.filter(basis=basis)
    salesperson_id = request.GET.get('salesperson_id')
    if salesperson_id:
        qs = qs.filter(salesperson_id=salesperson_id)
    category_id = request.GET.get('category_id')
    if category_id:
        qs = qs.filter(category_id=category_id)
    active = request.GET.get('is_active')
    if active in ('true', 'false'):
        qs = qs.filter(is_active=active == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(name__icontains=q)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    serialized = CommissionRuleSerializer(qs[start:start + page_size], many=True)
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serialized.data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_rule:create')
def rule_create(request):
    serializer = CommissionRuleWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    salesperson = None
    if data.get('salesperson_id'):
        salesperson, error = _resolve_user(data['salesperson_id'])
        if error:
            return error
    category, error = _resolve_category(data.get('category_id'))
    if error:
        return error
    try:
        rule = services.create_rule(
            name=data['name'], salesperson=salesperson, category=category,
            basis=data['basis'], rate=data['rate'], priority=data.get('priority', 0),
            effective_from=data.get('effective_from'), effective_to=data.get('effective_to'),
            is_active=data.get('is_active', True), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_rule:view')
def rule_detail(request, pk):
    rule = _get_rule(pk)
    if rule is None:
        return Response({'error': '佣金规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(CommissionRuleSerializer(rule).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_rule:update')
def rule_update(request, pk):
    rule = _get_rule(pk)
    if rule is None:
        return Response({'error': '佣金规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = CommissionRuleWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    kwargs = {}
    if 'salesperson_id' in data:
        if data['salesperson_id'] is None:
            kwargs['salesperson'] = None
        else:
            salesperson, error = _resolve_user(data['salesperson_id'])
            if error:
                return error
            kwargs['salesperson'] = salesperson
    if 'category_id' in data:
        category, error = _resolve_category(data['category_id'])
        if error:
            return error
        kwargs['category'] = category
    for field in (
        'name', 'basis', 'rate', 'priority', 'effective_from', 'effective_to',
        'is_active', 'note',
    ):
        if field in data:
            kwargs[field] = data[field]
    try:
        rule = services.update_rule(rule, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRuleSerializer(rule).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_rule:delete')
def rule_delete(request, pk):
    rule = _get_rule(pk)
    if rule is None:
        return Response({'error': '佣金规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_rule(rule)
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 佣金单
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:view')
def run_list(request):
    qs = (
        CommissionRun.objects.for_user(request.user)
        .select_related('salesperson', 'payable', 'created_by')
    )
    run_status = request.GET.get('status')
    if run_status:
        qs = qs.filter(status=run_status)
    basis = request.GET.get('basis')
    if basis:
        qs = qs.filter(basis=basis)
    salesperson_id = request.GET.get('salesperson_id')
    if salesperson_id:
        qs = qs.filter(salesperson_id=salesperson_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(salesperson__username__icontains=q)
            | Q(salesperson__first_name__icontains=q) | Q(salesperson__last_name__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    serialized = CommissionRunListSerializer(qs[start:start + page_size], many=True)
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serialized.data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:create')
def run_create(request):
    serializer = CommissionRunWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    salesperson, error = _resolve_user(data['salesperson_id'])
    if error:
        return error
    try:
        run = services.create_run(
            salesperson=salesperson,
            period_start=data['period_start'],
            period_end=data['period_end'],
            basis=data['basis'],
            note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRunSerializer(run).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:view')
def run_detail(request, pk):
    run = (
        CommissionRun.objects.for_user(request.user)
        .select_related('salesperson', 'payable', 'created_by')
        .filter(pk=pk)
        .first()
    )
    if run is None:
        return Response({'error': '佣金单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(CommissionRunSerializer(run).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:calculate')
def run_calculate(request, pk):
    run = _get_run(pk, request.user)
    if run is None:
        return Response({'error': '佣金单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        run = services.calculate_run(run, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRunSerializer(run).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:post')
def run_post(request, pk):
    run = _get_run(pk, request.user)
    if run is None:
        return Response({'error': '佣金单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        run = services.post_run(run, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRunSerializer(run).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:cancel')
def run_cancel(request, pk):
    run = _get_run(pk, request.user)
    if run is None:
        return Response({'error': '佣金单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        run = services.cancel_run(run, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRunSerializer(run).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:commission_run:delete')
def run_delete(request, pk):
    run = _get_run(pk, request.user)
    if run is None:
        return Response({'error': '佣金单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_run(run)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)
