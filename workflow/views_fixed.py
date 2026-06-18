from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from users.models import User as CustomUser
from roles.models import Role
from audit.models import OperationLog

# API视图函数（用于urls_api.py） - FIXED WITH AUTHENTICATION
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_processes(request):
    """获取审批流程列表（API）"""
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

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_process_detail(request, pk):
    """获取审批流程详情（API）"""
    process = get_object_or_404(ApprovalFlow, pk=pk)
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

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_records(request):
    """获取审批记录列表（API）"""
    records = ApprovalRecord.objects.all()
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

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_approval_record_detail(request, pk):
    """获取审批记录详情（API）"""
    record = get_object_or_404(ApprovalRecord, pk=pk)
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

# 原有的视图函数 (already have @login_required)
@login_required
def approval_flow_list(request):
    """审批流程列表"""
    flows = ApprovalFlow.objects.filter(is_active=True)
    return render(request, 'workflow/flow_list.html', {
        'flows': flows,
        'title': '审批流程管理'
    })

@login_required
def approval_flow_detail(request, pk):
    """审批流程详情"""
    flow = get_object_or_404(ApprovalFlow, pk=pk)
    nodes = flow.nodes.all()
    return render(request, 'workflow/flow_detail.html', {
        'flow': flow,
        'nodes': nodes,
        'title': f'审批流程: {flow.name}'
    })

@login_required
def approval_record_list(request):
    """审批记录列表"""
    # 获取当前用户相关的审批记录
    user = request.user
    
    # 待审批的记录（分配给当前用户的）
    pending_records = ApprovalRecord.objects.filter(
        assignments__assigned_to=user,
        assignments__status='pending',
        status='pending'
    ).distinct()
    
    # 已处理的记录
    processed_records = ApprovalRecord.objects.filter(
        logs__user=user
    ).distinct()
    
    # 所有记录
    all_records = ApprovalRecord.objects.all()
    
    return render(request, 'workflow/record_list.html', {
        'pending_records': pending_records,
        'processed_records': processed_records,
        'all_records': all_records,
        'title': '审批中心'
    })

@login_required
def approval_record_detail(request, pk):
    """审批记录详情"""
    record = get_object_or_404(ApprovalRecord, pk=pk)
    
    # 检查用户是否有权限查看
    if not (request.user == record.created_by or 
            record.assignments.filter(assigned_to=request.user, status='pending').exists()):
        return HttpResponseForbidden()
    
    logs = record.logs.all()
    assignments = record.assignments.all()
    
    return render(request, 'workflow/record_detail.html', {
        'record': record,
        'logs': logs,
        'assignments': assignments,
        'title': f'审批详情: {record.content_object}'
    })

@login_required
@csrf_exempt
def submit_for_approval(request, content_type_id, object_id):
    """提交审批"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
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
                return JsonResponse({
                    'error': '该对象已有审批记录',
                    'record_id': existing_record.id
                }, status=400)
            
            # 获取默认审批流程（可配置）
            default_flow = ApprovalFlow.objects.filter(is_active=True).first()
            if not default_flow:
                return JsonResponse({'error': '没有可用的审批流程'}, status=400)
            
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
                category='data_op',
                level='INFO',
                changes={
                    'action': 'submit_approval',
                    'object_type': content_type.model,
                    'object_id': object_id,
                    'flow_id': default_flow.id
                }
            )
            
            return JsonResponse({
                'success': True,
                'record_id': record.id,
                'message': '提交审批成功'
            })
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@csrf_exempt
def approve_request(request, record_id):
    """审批通过"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
    try:
        with transaction.atomic():
            record = get_object_or_404(ApprovalRecord, pk=record_id)
            
            # 检查用户是否有权限审批
            current_assignment = record.assignments.filter(
                assigned_to=request.user,
                status='pending'
            ).first()
            
            if not current_assignment:
                return JsonResponse({'error': '无权审批此记录'}, status=403)
            
            # 更新分配状态
            current_assignment.status = 'completed'
            current_assignment.completed_at = timezone.now()
            current_assignment.save()
            
            # 记录审批日志
            log = ApprovalLog.objects.create(
                record=record,
                user=request.user,
                action='approve',
                comment=request.POST.get('comment', ''),
                changes={
                    'previous_status': record.status,
                    'current_status': 'approved'
                }
            )
            
            # 更新记录状态
            if record.flow.nodes.last() == current_assignment.node:
                record.status = 'approved'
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
                    record.status = 'approved'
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
                category='data_op',
                level='INFO',
                changes={
                    'action': 'approve',
                    'comment': log.comment,
                    'previous_status': 'pending',
                    'new_status': record.status
                }
            )
            
            return JsonResponse({
                'success': True,
                'message': '审批通过成功'
            })
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@csrf_exempt
def reject_request(request, record_id):
    """驳回审批"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
    try:
        with transaction.atomic():
            record = get_object_or_404(ApprovalRecord, pk=record_id)
            
            # 检查用户是否有权限驳回
            current_assignment = record.assignments.filter(
                assigned_to=request.user,
                status='pending'
            ).first()
            
            if not current_assignment:
                return JsonResponse({'error': '无权驳回此记录'}, status=403)
            
            # 更新分配状态
            current_assignment.status = 'rejected'
            current_assignment.completed_at = timezone.now()
            current_assignment.save()
            
            # 记录驳回日志
            log = ApprovalLog.objects.create(
                record=record,
                user=request.user,
                action='reject',
                comment=request.POST.get('comment', ''),
                changes={
                    'previous_status': record.status,
                    'current_status': 'rejected'
                }
            )
            
            # 更新记录状态
            record.status = 'rejected'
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
                category='data_op',
                level='WARNING',
                changes={
                    'action': 'reject',
                    'comment': log.comment,
                    'previous_status': 'pending',
                    'new_status': 'rejected'
                }
            )
            
            return JsonResponse({
                'success': True,
                'message': '审批驳回成功'
            })
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def create_approval_flow(request):
    """创建审批流程"""
    if request.method == 'POST':
        # 简化处理
        name = request.POST.get('name')
        description = request.POST.get('description')
        
        if name:
            flow = ApprovalFlow.objects.create(
                name=name,
                description=description,
                created_by=request.user
            )
            # 记录操作日志
            OperationLog.objects.create(
                user=request.user,
                action='CREATE',
                content_type=ContentType.objects.get_for_model(flow),
                object_id=flow.id,
                description=f'创建审批流程: {flow.name}',
                category='config_op',
                level='INFO',
                changes={
                    'name': flow.name,
                    'description': flow.description
                }
            )
            messages.success(request, '审批流程创建成功')
            return redirect('workflow:flow_detail', pk=flow.pk)
    
    return render(request, 'workflow/create_flow.html', {
        'title': '创建审批流程'
    })