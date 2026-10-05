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
from .models import ApprovalPolicy, ApprovalRecord
from .serializers_approval import (
    ApprovalPolicySerializer,
    ApprovalRecordDetailSerializer,
    ApprovalRecordSerializer,
)


def _get_policy(pk):
    return ApprovalPolicy.objects.select_related('flow').filter(pk=pk).first()


def _get_record(pk):
    return ApprovalRecord.objects.select_related('flow', 'current_node').filter(pk=pk).first()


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
    qs = ApprovalRecord.objects.select_related('flow', 'current_node', 'created_by')
    record_status = request.GET.get('status')
    if record_status:
        qs = qs.filter(status=record_status)
    doc_type = request.GET.get('doc_type')
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    if request.GET.get('mine') in ('1', 'true'):
        from .models import ApprovalAssignment
        assigned_ids = ApprovalAssignment.objects.filter(
            assigned_to=request.user, status='pending',
        ).values_list('record_id', flat=True)
        qs = qs.filter(Q(id__in=list(assigned_ids)) | Q(created_by=request.user, status='pending'))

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
    record = _get_record(pk)
    if record is None:
        return Response({'error': '审批单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ApprovalRecordDetailSerializer(record).data)


def _handle_record(request, pk, action):
    record = _get_record(pk)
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
    record = _get_record(record.pk)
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
