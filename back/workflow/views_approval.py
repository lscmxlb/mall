"""审批策略配置与审批单处理 API（D19 / P2-4）。

权限键（三段式，D14）：workflow:policy:view/create/update/delete、
workflow:approval:view/approve/reject。
"""
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import (
    ApprovalAssignment,
    ApprovalFlow,
    ApprovalNode,
    ApprovalPolicy,
    ApprovalRecord,
)
from .serializers_approval import (
    ApprovalPolicySerializer,
    ApprovalRecordDetailSerializer,
    ApprovalRecordSerializer,
    FlowSerializer,
    FlowWriteSerializer,
)


def _get_policy(pk):
    return ApprovalPolicy.objects.select_related('flow').filter(pk=pk).first()


def _get_record(pk, user):
    """详情/审批入口：数据范围内可见，或该记录被分配给我（跨部门审批人不受数据范围限制）。"""
    record = (
        ApprovalRecord.objects.for_user(user)
        .select_related('flow', 'current_node').filter(pk=pk).first()
    )
    if record is None:
        record = (
            ApprovalRecord.objects.select_related('flow', 'current_node')
            .filter(pk=pk, assignments__assigned_to=user).first()
        )
    return record


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:view')
def policy_list(request):
    """审批策略列表：doc_type / is_active 筛选。"""
    qs = ApprovalPolicy.objects.select_related('flow')
    doc_type = request.GET.get('doc_type')
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    serializer = ApprovalPolicySerializer(qs.order_by('doc_type', 'priority', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:create')
def policy_create(request):
    serializer = ApprovalPolicySerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(created_by=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:view')
def policy_detail(request, pk):
    policy = _get_policy(pk)
    if policy is None:
        return Response({'error': '审批策略不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ApprovalPolicySerializer(policy).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:update')
def policy_update(request, pk):
    policy = _get_policy(pk)
    if policy is None:
        return Response({'error': '审批策略不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ApprovalPolicySerializer(policy, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:delete')
def policy_delete(request, pk):
    policy = _get_policy(pk)
    if policy is None:
        return Response({'error': '审批策略不存在'}, status=status.HTTP_404_NOT_FOUND)
    policy.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:view')
def approval_list(request):
    """审批单列表：status / doc_type / mine（我的待办）筛选。"""
    qs = ApprovalRecord.objects.for_user(request.user).select_related(
        'flow', 'current_node', 'created_by', 'org', 'department',
    )
    # 分配给我的待办不受数据范围限制，否则跨部门审批人看不到待办
    assigned_ids = (
        ApprovalAssignment.objects.filter(assigned_to=request.user)
        .values_list('record_id', flat=True)
    )
    qs = ApprovalRecord.objects.filter(
        Q(pk__in=qs.values('pk')) | Q(pk__in=list(assigned_ids))
    ).select_related('flow', 'current_node', 'created_by', 'org', 'department')
    record_status = request.GET.get('status')
    if record_status:
        qs = qs.filter(status=record_status)
    doc_type = request.GET.get('doc_type')
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    if request.GET.get('mine') in ('1', 'true'):
        mine_ids = ApprovalAssignment.objects.filter(
            assigned_to=request.user, status='pending',
        ).values_list('record_id', flat=True)
        qs = qs.filter(Q(id__in=list(mine_ids)) | Q(created_by=request.user, status='pending'))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = ApprovalRecordSerializer(
        qs.order_by('-created_at')[start:start + page_size], many=True,
    )
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:view')
def approval_detail(request, pk):
    record = _get_record(pk, request.user)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ApprovalRecordDetailSerializer(record).data)


def _handle_record(request, pk, action):
    record = _get_record(pk, request.user)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    comment = ''
    if isinstance(request.data, dict):
        comment = request.data.get('comment', '') or ''
    handler = services.approve_record if action == 'approve' else services.reject_record
    try:
        record = handler(record, request.user, comment=comment)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    record = _get_record(record.pk, request.user)
    return Response(ApprovalRecordDetailSerializer(record).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:approve')
def approval_approve(request, pk):
    return _handle_record(request, pk, 'approve')


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:reject')
def approval_reject(request, pk):
    return _handle_record(request, pk, 'reject')


def _find_user(pk):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.filter(pk=pk).first() if pk else None


def _node_or_current(record, node_id):
    if not node_id:
        return record.current_node
    return ApprovalNode.objects.filter(pk=node_id).first()


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:approve')
def approval_add_sign(request, pk):
    """加签：在当前节点追加审批人。"""
    record = _get_record(pk, request.user)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    data = request.data if isinstance(request.data, dict) else {}
    user = _find_user(data.get('user_id'))
    node = _node_or_current(record, data.get('node_id'))
    try:
        record = services.add_assignee(
            record, user, request.user, node=node, comment=data.get('comment', '') or '')
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    record = _get_record(record.pk, request.user)
    return Response(ApprovalRecordDetailSerializer(record).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:approve')
def approval_reassign(request, pk):
    """转办：把待办转给其他审批人。"""
    record = _get_record(pk, request.user)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    data = request.data if isinstance(request.data, dict) else {}
    from_user = _find_user(data.get('from_user_id')) or request.user
    to_user = _find_user(data.get('to_user_id'))
    node = _node_or_current(record, data.get('node_id'))
    try:
        record = services.reassign(
            record, from_user, to_user, request.user, node=node,
            comment=data.get('comment', '') or '')
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    record = _get_record(record.pk, request.user)
    return Response(ApprovalRecordDetailSerializer(record).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:approval:approve')
def approval_return_to(request, pk):
    """退回指定节点重新审批。"""
    record = _get_record(pk, request.user)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    data = request.data if isinstance(request.data, dict) else {}
    node = ApprovalNode.objects.filter(pk=data.get('node_id')).first()
    if node is None:
        return Response({'error': '目标节点不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        record = services.return_to_node(
            record, node, request.user, comment=data.get('comment', '') or '')
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    record = _get_record(record.pk, request.user)
    return Response(ApprovalRecordDetailSerializer(record).data)


def _replace_nodes(flow, nodes_data):
    """整体替换节点（order 按数组顺序 1..n 重排）。"""
    flow.nodes.all().delete()
    for index, node_data in enumerate(nodes_data, start=1):
        ApprovalNode.objects.create(flow=flow, order=index, **node_data)


def _flow_has_pending(flow):
    return ApprovalRecord.objects.filter(flow=flow, status='pending').exists()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:view')
def flow_list(request):
    """审批流列表（含节点明细，供策略选择与节点配置）。"""
    qs = ApprovalFlow.objects.prefetch_related('nodes')
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    serializer = FlowSerializer(qs.order_by('-created_at'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:create')
def flow_create(request):
    serializer = FlowWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    flow = ApprovalFlow.objects.create(
        name=data['name'],
        description=data.get('description', ''),
        is_active=data.get('is_active', True),
        created_by=request.user,
    )
    _replace_nodes(flow, data.get('nodes', []))
    return Response(FlowSerializer(flow).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:update')
def flow_update(request, pk):
    flow = ApprovalFlow.objects.filter(pk=pk).first()
    if flow is None:
        return Response({'error': '审批流不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = FlowWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if data.get('nodes') is not None and _flow_has_pending(flow):
        return Response(
            {'error': '该审批流存在进行中的审批单，暂不能修改节点'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    flow.name = data['name']
    flow.description = data.get('description', '')
    flow.is_active = data.get('is_active', True)
    flow.save(update_fields=['name', 'description', 'is_active', 'updated_at'])
    if data.get('nodes') is not None:
        _replace_nodes(flow, data['nodes'])
    return Response(FlowSerializer(flow).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:delete')
def flow_delete(request, pk):
    from django.db.models.deletion import ProtectedError

    flow = ApprovalFlow.objects.filter(pk=pk).first()
    if flow is None:
        return Response({'error': '审批流不存在'}, status=status.HTTP_404_NOT_FOUND)
    if flow.policies.exists():
        return Response(
            {'error': '该审批流已被审批策略引用，不能删除；请先调整或删除相关策略'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        flow.delete()
    except ProtectedError:
        return Response(
            {'error': '该审批流已有审批记录，不能删除；可将状态改为停用'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(status=status.HTTP_204_NO_CONTENT)


# --- 企业微信审批对接 ---
from rest_framework.decorators import permission_classes
from rest_framework.permissions import AllowAny
from .models import WecomApprovalSetting, WecomApprovalSync
from .serializers_approval import WecomApprovalSettingSerializer, WecomApprovalSyncSerializer


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:view')
def wecom_setting_list(request):
    if request.method == 'GET':
        rows = WecomApprovalSetting.objects.all()
        return Response({'count': rows.count(), 'results': WecomApprovalSettingSerializer(rows, many=True).data})
    serializer = WecomApprovalSettingSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:update')
def wecom_setting_update(request, pk):
    row = WecomApprovalSetting.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': '配置不存在'}, status=404)
    serializer = WecomApprovalSettingSerializer(row, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('workflow:policy:view')
def wecom_sync_list(request):
    if request.method == 'GET':
        qs = WecomApprovalSync.objects.select_related('record')
        record = request.GET.get('record')
        sync_status = request.GET.get('status')
        if record:
            qs = qs.filter(record_id=record)
        if sync_status:
            qs = qs.filter(status=sync_status)
        return Response({'count': qs.count(), 'results': WecomApprovalSyncSerializer(qs, many=True).data})
    serializer = WecomApprovalSyncSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def wecom_callback(request):
    """企业微信审批状态回调：校验配置 Token 后更新映射状态。"""
    token = request.data.get('token') or request.GET.get('token')
    sp_no = request.data.get('sp_no') or request.data.get('spNo')
    if not token or not sp_no:
        return Response({'error': '缺少 token 或 sp_no'}, status=status.HTTP_400_BAD_REQUEST)
    if not WecomApprovalSetting.objects.filter(callback_token=token, enabled=True).exists():
        return Response({'error': 'Token 无效'}, status=status.HTTP_403_FORBIDDEN)
    row = WecomApprovalSync.objects.filter(sp_no=sp_no).first()
    if row is None:
        return Response({'error': '审批单映射不存在'}, status=status.HTTP_404_NOT_FOUND)
    sync_status = int(request.data.get('status', 1))
    row.status = sync_status if sync_status in (0, 1, 2) else 2
    row.message = str(request.data.get('message', ''))[:255]
    row.raw = request.data if isinstance(request.data, dict) else {}
    row.save(update_fields=['status', 'message', 'raw', 'updated_at'])
    return Response(WecomApprovalSyncSerializer(row).data)
