from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from .models import ScheduledTask, TaskExecutionLog, WorkerStatus
from users.models import User as CustomUser
from audit.models import OperationLog
from scheduling.tasks import run_scheduled_task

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
                celery_task=request.POST.get('celery_task', '').strip(),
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
    """立即执行任务：提交 Celery 异步执行后立刻返回，执行结果由任务回填日志。"""
    if request.method != 'POST':
        return JsonResponse({'error': '只支持POST请求'}, status=405)

    try:
        task = get_object_or_404(ScheduledTask, pk=pk)
        if not task.celery_task:
            return JsonResponse({'error': '该任务未配置 Celery 任务路径（celery_task）'}, status=400)

        log = TaskExecutionLog.objects.create(
            task=task,
            status='started',
            start_time=timezone.now(),
            output=f'已提交 Celery：{task.celery_task}'
        )
        tenant = getattr(request, 'tenant', None)
        result = run_scheduled_task.apply_async(kwargs={
            'log_id': log.id,
            'tenant_code': tenant.code if tenant else '',
        })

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
                'execution_id': log.id,
                'celery_task_id': result.id,
            }
        )

        return JsonResponse({
            'success': True,
            'log_id': log.id,
            'celery_task_id': result.id,
            'message': '任务已提交执行'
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