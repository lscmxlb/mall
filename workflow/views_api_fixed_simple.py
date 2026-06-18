from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.contenttypes.models import ContentType
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import ApprovalFlow, ApprovalRecord, ApprovalLog, ApprovalAssignment
from users.models import User as CustomUser
from audit.models import OperationLog
from django.utils import timezone

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_processes(request):
    """获取审批流程列表"""
    try:
        processes = ApprovalFlow.objects.filter(is_active=True)
        data = [{
            'id': p.id,
            'name': p.name,
            'description': p.description,
            'is_active': p.is_active,
            'created_by': str(p.created_by),
            'created_at': p.created_at.isoformat(),
            'updated_at': p.updated_at.isoformat()
        } for p in processes]
        return Response({'results': data})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_process_detail(request, pk):
    """获取审批流程详情"""
    try:
        process = get_object_or_404(ApprovalFlow, pk=pk)
        
        # Only allow access to own processes or if staff
        if not (request.user.is_staff or request.user == process.created_by):
            return Response({'error': '无权访问此审批流程'}, status=status.HTTP_403_FORBIDDEN)
        
        data = {
            'id': process.id,
            'name': process.name,
            'description': process.description,
            'is_active': process.is_active,
            'created_by': str(process.created_by),
            'created_at': process.created_at.isoformat(),
            'updated_at': process.updated_at.isoformat()
        }
        return Response(data)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_records(request):
    """获取审批记录列表"""
    try:
        # Only return user's own records unless staff
        if request.user.is_staff:
            records = ApprovalRecord.objects.all()
        else:
            records = ApprovalRecord.objects.filter(created_by=request.user)
        
        data = [{
            'id': r.id,
            'flow_id': r.flow_id,
            'content_type': r.content_type.model,
            'object_id': r.object_id,
            'status': r.status,
            'current_node': r.current_node.name if r.current_node else None,
            'created_by': str(r.created_by),
            'created_at': r.created_at.isoformat(),
            'updated_at': r.updated_at.isoformat()
        } for r in records]
        return Response({'results': data})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_record_detail(request, pk):
    """获取审批记录详情"""
    try:
        record = get_object_or_404(ApprovalRecord, pk=pk)
        
        # Check if user has access to this record
        is_assignee = ApprovalAssignment.objects.filter(
            record=record, 
            assignee=request.user, 
            status='PENDING'
        ).exists()
        
        has_permission = (
            request.user.is_staff or 
            request.user == record.created_by or 
            is_assignee
        )
        
        if not has_permission:
            return Response({'error': '无权访问此审批记录'}, status=status.HTTP_403_FORBIDDEN)
        
        data = {
            'id': record.id,
            'flow_id': record.flow_id,
            'content_type': record.content_type.model,
            'object_id': record.object_id,
            'status': record.status,
            'current_node': record.current_node.name if record.current_node else None,
            'created_by': str(record.created_by),
            'created_at': record.created_at.isoformat(),
            'updated_at': record.updated_at.isoformat()
        }
        return Response(data)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)