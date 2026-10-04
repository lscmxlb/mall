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
from users.permissions import check_user_permission, log_permission_check
import logging

logger = logging.getLogger(__name__)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_processes(request):
    """获取审批流程列表"""
    try:
        # 权限检查：需要查看审批流程的权限
        if not check_user_permission(request.user, 'view_approvalflow'):
            log_permission_check(request, 'get_approval_processes', False, '缺少view_approvalflow权限')
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
        
        log_permission_check(request, 'get_approval_processes', True)
        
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
        logger.error(f"Error in get_approval_processes: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_process_detail(request, pk):
    """获取审批流程详情"""
    try:
        process = get_object_or_404(ApprovalFlow, pk=pk)
        
        # 权限检查：只有创建者、管理员或有特定权限的用户可以查看详情
        has_permission = (
            request.user.is_staff or 
            request.user == process.created_by or
            check_user_permission(request.user, 'view_approvalflow')
        )
        
        if not has_permission:
            log_permission_check(request, 'get_approval_process_detail', False, f'无权访问审批流程 {pk}')
            return Response({'error': '无权访问此审批流程'}, status=status.HTTP_403_FORBIDDEN)
        
        log_permission_check(request, 'get_approval_process_detail', True, f'访问审批流程 {pk}')
        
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
        logger.error(f"Error in get_approval_process_detail: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_records(request):
    """获取审批记录列表"""
    try:
        # 权限检查：需要查看审批记录的权限
        if not check_user_permission(request.user, 'view_approvalrecord'):
            log_permission_check(request, 'get_approval_records', False, '缺少view_approvalrecord权限')
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
        
        log_permission_check(request, 'get_approval_records', True)
        
        # 只返回用户相关的审批记录（如果是普通用户）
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
        logger.error(f"Error in get_approval_records: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_record_detail(request, pk):
    """获取审批记录详情"""
    try:
        record = get_object_or_404(ApprovalRecord, pk=pk)
        
        # 权限检查：只有创建者、审批人、管理员或有特定权限的用户可以查看详情
        is_assignee = ApprovalAssignment.objects.filter(
            record=record, 
            assignee=request.user, 
            status='PENDING'
        ).exists()
        
        has_permission = (
            request.user.is_staff or 
            request.user == record.created_by or 
            is_assignee or
            check_user_permission(request.user, 'view_approvalrecord')
        )
        
        if not has_permission:
            log_permission_check(request, 'get_approval_record_detail', False, f'无权访问审批记录 {pk}')
            return Response({'error': '无权访问此审批记录'}, status=status.HTTP_403_FORBIDDEN)
        
        log_permission_check(request, 'get_approval_record_detail', True, f'访问审批记录 {pk}')
        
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
        logger.error(f"Error in get_approval_record_detail: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# 安全的submit_for_approval函数
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_for_approval_api(request, content_type_id, object_id):
    """提交审批（API版本）"""
    from django.db import transaction
    from django.contrib.contenttypes.models import ContentType
    
    try:
        with transaction.atomic():
            content_type = get_object_or_404(ContentType, id=content_type_id)
            obj = get_object_or_404(content_type.model_class(), id=object_id)
            
            # 检查是否已有审批记录
            existing_record = ApprovalRecord.objects.filter(
                content_type=content_type,
                object_id=object_id
            ).first()
            
            if existing_record:
                return Response({
                    'error': '该对象已有审批记录',
                    'record_id': existing_record.id
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取默认审批流程（可配置）
            default_flow = ApprovalFlow.objects.filter(is_active=True).first()
            if not default_flow:
                return Response({'error': '没有可用的审批流程'}, status=status.HTTP_400_BAD_REQUEST)
            
            # 创建审批记录
            record = ApprovalRecord.objects.create(
                flow=default_flow,
                content_type=content_type,
                object_id=object_id,
                created_by=request.user,
                status='pending',
                current_node=default_flow.nodes.first()
            )
            
            # 创建第一个任务分配
            first_node = default_flow.nodes.first()
            if first_node:
                Assignment = ApprovalAssignment.objects.create(
                    record=record,
                    node=first_node,
                    assigned_to=request.user
                )
                
                # 记录日志
                ApprovalLog.objects.create(
                    record=record,
                    user=request.user,
                    action='assign',
                    comment=f'提交审批: {obj}',
                    changes={
                        'object': str(obj),
                        'flow': str(default_flow),
                        'node': str(first_node)
                    }
                )
            
            # 记录操作日志
            OperationLog.objects.create(
                user=request.user,
                action='CREATE',
                content_type=ContentType.objects.get_for_model(record),
                object_id=record.id,
                description=f'提交审批: {obj}',
                category='workflow',
                level='INFO',
                changes={
                    'action': 'submit',
                    'object_type': content_type.model,
                    'object_id': object_id,
                    'flow_id': default_flow.id
                }
            )
            
            return Response({
                'success': True,
                'record_id': record.id,
                'message': '提交审批成功'
            })
            
    except Exception as e:
        logger.error(f"Error in submit_for_approval_api: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# 安全的approve_request函数
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def approve_request_api(request, record_id):
    """审批通过（API版本）"""
    from django.db import transaction
    from django.utils import timezone
    
    try:
        with transaction.atomic():
            record = get_object_or_404(ApprovalRecord, pk=record_id)
            
            # 检查用户是否有权限审批
            current_assignment = record.assignments.filter(
                assigned_to=request.user,
                status='PENDING'
            ).first()
            
            if not current_assignment:
                return Response({'error': '无权审批此记录'}, status=status.HTTP_403_FORBIDDEN)
            
            # 更新分配状态
            current_assignment.status = 'COMPLETED'
            current_assignment.completed_at = timezone.now()
            current_assignment.save()
            
            # 记录审批日志
            log = ApprovalLog.objects.create(
                record=record,
                user=request.user,
                action='approve',
                comment=request.data.get('comment', ''),
                changes={
                    'previous_status': record.status,
                    'current_status': 'approved'
                }
            )
            
            # 更新记录状态
            if record.flow.nodes.last() == current_assignment.node:
                record.status = 'APPROVED'
                record.approved_at = timezone.now()
            else:
                # 获取下一个节点
                next_node = record.flow.nodes.filter(order__gt=current_assignment.node.order).first()
                if next_node:
                    record.current_node = next_node
                    # 创建下一个任务分配
                    next_assignment = ApprovalAssignment.objects.create(
                        record=record,
                        node=next_node,
                        assigned_to=request.user  # 简化：分配给同一用户
                    )
                else:
                    record.status = 'APPROVED'
                    record.approved_at = timezone.now()
            
            record.updated_at = timezone.now()
            record.save()
            
            # 记录操作日志
            OperationLog.objects.create(
                user=request.user,
                action='UPDATE',
                content_type=ContentType.objects.get_for_model(record),
                object_id=record.id,
                description=f'审批通过: {record.content_object}',
                category='workflow',
                level='INFO',
                changes={
                    'action': 'approve',
                    'comment': log.comment,
                    'previous_status': 'pending',
                    'new_status': record.status
                }
            )
            
            return Response({
                'success': True,
                'message': '审批通过成功'
            })
            
    except Exception as e:
        logger.error(f"Error in approve_request_api: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# 安全的reject_request函数
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def reject_request_api(request, record_id):
    """驳回审批（API版本）"""
    from django.db import transaction
    from django.utils import timezone
    
    try:
        with transaction.atomic():
            record = get_object_or_404(ApprovalRecord, pk=record_id)
            
            # 检查用户是否有权限驳回
            current_assignment = record.assignments.filter(
                assigned_to=request.user,
                status='PENDING'
            ).first()
            
            if not current_assignment:
                return Response({'error': '无权驳回此记录'}, status=status.HTTP_403_FORBIDDEN)
            
            # 更新分配状态
            current_assignment.status = 'REJECTED'
            current_assignment.completed_at = timezone.now()
            current_assignment.save()
            
            # 记录驳回日志
            log = ApprovalLog.objects.create(
                record=record,
                user=request.user,
                action='reject',
                comment=request.data.get('comment', ''),
                changes={
                    'previous_status': record.status,
                    'current_status': 'rejected'
                }
            )
            
            # 更新记录状态
            record.status = 'REJECTED'
            record.rejected_at = timezone.now()
            record.updated_at = timezone.now()
            record.save()
            
            # 记录操作日志
            OperationLog.objects.create(
                user=request.user,
                action='UPDATE',
                content_type=ContentType.objects.get_for_model(record),
                object_id=record.id,
                description=f'审批驳回: {record.content_object}',
                category='workflow',
                level='WARNING',
                changes={
                    'action': 'reject',
                    'comment': log.comment,
                    'previous_status': 'pending',
                    'new_status': 'rejected'
                }
            )
            
            return Response({
                'success': True,
                'message': '审批驳回成功'
            })
            
    except Exception as e:
        logger.error(f"Error in reject_request_api: {str(e)}")
        return Response({'error': '内部服务器错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)