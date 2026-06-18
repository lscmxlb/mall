from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from django.contrib.contenttypes.models import ContentType
from .models import ScheduledTask, TaskExecutionLog, WorkerStatus
from users.models import User as CustomUser
from audit.models import OperationLog

@login_required
def scheduled_tasks_list(request):
    """定时任务列表"""
    tasks = ScheduledTask.objects.all()
    workers = WorkerStatus.objects.all()
    return render(request, 'tools/task_list.html', {
        'tasks': tasks,
        'workers': workers,
        'title': '定时任务管理'
    })

@login_required
def task_detail(request, pk):
    """定时任务详情"""
    task = get_object_or_404(ScheduledTask, pk=pk)
    logs = task.taskexecutionlog_set.all().order_by('-start_time')[:10]
    return render(request, 'tools/task_detail.html', {
        'task': task,
        'logs': logs,
        'title': f'定时任务详情: {task.get_name_display()}'
    })

@login_required
@csrf_exempt
def create_scheduled_task(request):
    """创建定时任务"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
    try:
        with transaction.atomic():
            name = request.POST.get('name')
            description = request.POST.get('description')
            cron_expression = request.POST.get('cron_expression')
            
            if not name or not cron_expression:
                return JsonResponse({'error': '名称和Cron表达式为必填项'}, status=400)
            
            task = ScheduledTask.objects.create(
                name=name,
                description=description,
                cron_expression=cron_expression,
                created_by=request.user
            )
            
            messages.success(request, '定时任务创建成功')
            return JsonResponse({
                'success': True,
                'task_id': task.id,
                'message': '定时任务创建成功'
            })
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@csrf_exempt
def run_task_now(request, pk):
    """立即执行任务"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
    try:
        task = get_object_or_404(ScheduledTask, pk=pk)
        
        # 创建执行日志
        log = TaskExecutionLog.objects.create(
            task=task,
            status='started',
            start_time=timezone.now(),
            output='任务开始执行...'
        )
        
        # 这里应该调用实际的任务执行逻辑
        # 模拟执行
        import time
        time.sleep(1)  # 模拟任务执行时间
        
        # 更新日志
        log.status = 'success'
        log.end_time = timezone.now()
        log.duration_seconds = (log.end_time - log.start_time).total_seconds()
        log.output = '任务执行成功'
        log.save()
        
        # 记录操作日志
        OperationLog.objects.create(
            user=request.user,
            action='UPDATE',
            content_type=ContentType.objects.get_for_model(task),
            object_id=task.id,
            description=f'手动执行定时任务: {task.get_name_display()}',
            category='system',
            level='INFO',
            changes={
                'previous_status': task.status,
                'new_status': 'executed',
                'execution_id': log.id
            }
        )
        
        return JsonResponse({
            'success': True,
            'log_id': log.id,
            'message': '任务执行成功'
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@csrf_exempt
def toggle_task_status(request, pk):
    """切换任务状态"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)
    
    try:
        task = get_object_or_404(ScheduledTask, pk=pk)
        
        # 切换状态
        if task.status == 'active':
            task.status = 'inactive'
        else:
            task.status = 'active'
        
        task.save()
        
        # 记录操作日志
        OperationLog.objects.create(
            user=request.user,
            action='UPDATE',
            content_type=ContentType.objects.get_for_model(task),
            object_id=task.id,
            description=f'切换定时任务状态: {task.get_name_display()} -> {task.get_status_display()}',
            category='system',
            level='INFO',
            changes={
                'previous_status': 'active' if task.status == 'inactive' else 'inactive',
                'new_status': task.status
            }
        )
        
        return JsonResponse({
            'success': True,
            'status': task.status,
            'message': f'任务状态已更新为: {task.get_status_display()}'
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)