from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import ScheduledTask, TaskExecutionLog, WorkerStatus
from django.utils import timezone
from users.permissions import check_user_permission
import logging

logger = logging.getLogger(__name__)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_scheduled_tasks(request):
    """获取定时任务列表 - 需要认证和查看权限"""
    try:
        # 检查权限
        if not check_user_permission(request.user, 'view_scheduledtask'):
            logger.warning(f"用户 {request.user.username} 无权访问定时任务列表")
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        tasks = ScheduledTask.objects.all()
        data = [{
            'id': t.id,
            'name': t.get_name_display(),
            'description': t.description,
            'status': t.status,
            'cron_expression': t.cron_expression,
            'last_run': t.last_run.isoformat() if t.last_run else None,
            'next_run': t.next_run.isoformat() if t.next_run else None,
            'created_by': str(t.created_by),
            'created_at': t.created_at.isoformat(),
            'updated_at': t.updated_at.isoformat()
        } for t in tasks]
        return Response({'results': data})
    except Exception as e:
        logger.error(f"获取定时任务列表失败: {str(e)}")
        return Response({'error': '服务器内部错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_scheduled_task_detail(request, pk):
    """获取定时任务详情 - 需要认证和查看权限"""
    try:
        # 检查权限
        if not check_user_permission(request.user, 'view_scheduledtask'):
            logger.warning(f"用户 {request.user.username} 无权访问定时任务详情 (ID: {pk})")
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        task = get_object_or_404(ScheduledTask, pk=pk)
        data = {
            'id': task.id,
            'name': task.get_name_display(),
            'description': task.description,
            'status': task.status,
            'cron_expression': task.cron_expression,
            'last_run': task.last_run.isoformat() if task.last_run else None,
            'next_run': task.next_run.isoformat() if task.next_run else None,
            'created_by': str(task.created_by),
            'created_at': task.created_at.isoformat(),
            'updated_at': task.updated_at.isoformat()
        }
        return Response(data)
    except Exception as e:
        logger.error(f"获取定时任务详情失败 (ID: {pk}): {str(e)}")
        return Response({'error': '服务器内部错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_task_execution_logs(request):
    """获取任务执行日志列表 - 需要认证和查看权限"""
    try:
        # 检查权限
        if not check_user_permission(request.user, 'view_taskexecutionlog'):
            logger.warning(f"用户 {request.user.username} 无权访问任务执行日志列表")
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        logs = TaskExecutionLog.objects.all().order_by('-start_time')
        data = [{
            'id': l.id,
            'task_id': l.task_id,
            'status': l.status,
            'start_time': l.start_time.isoformat(),
            'end_time': l.end_time.isoformat() if l.end_time else None,
            'duration_seconds': l.duration_seconds,
            'output': l.output,
            'error_message': l.error_message
        } for l in logs]
        return Response({'results': data})
    except Exception as e:
        logger.error(f"获取任务执行日志列表失败: {str(e)}")
        return Response({'error': '服务器内部错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_task_execution_log_detail(request, pk):
    """获取任务执行日志详情 - 需要认证和查看权限"""
    try:
        # 检查权限
        if not check_user_permission(request.user, 'view_taskexecutionlog'):
            logger.warning(f"用户 {request.user.username} 无权访问任务执行日志详情 (ID: {pk})")
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        log = get_object_or_404(TaskExecutionLog, pk=pk)
        data = {
            'id': log.id,
            'task_id': log.task_id,
            'status': log.status,
            'start_time': log.start_time.isoformat(),
            'end_time': log.end_time.isoformat() if log.end_time else None,
            'duration_seconds': log.duration_seconds,
            'output': log.output,
            'error_message': log.error_message
        }
        return Response(data)
    except Exception as e:
        logger.error(f"获取任务执行日志详情失败 (ID: {pk}): {str(e)}")
        return Response({'error': '服务器内部错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_worker_status(request):
    """获取Worker状态列表 - 需要认证和查看权限"""
    try:
        # 检查权限
        if not check_user_permission(request.user, 'view_workerstatus'):
            logger.warning(f"用户 {request.user.username} 无权访问Worker状态列表")
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        workers = WorkerStatus.objects.all()
        data = [{
            'id': w.id,
            'hostname': w.hostname,
            'status': w.status,
            'active_tasks': w.active_tasks,
            'total_tasks': w.total_tasks,
            'last_heartbeat': w.last_heartbeat.isoformat(),
            'created_at': w.created_at.isoformat(),
            'updated_at': w.updated_at.isoformat()
        } for w in workers]
        return Response({'results': data})
    except Exception as e:
        logger.error(f"获取Worker状态列表失败: {str(e)}")
        return Response({'error': '服务器内部错误'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)