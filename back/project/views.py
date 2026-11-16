"""项目域 API（M4-2）：项目树、项目领料、费用类型、工时费用。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.doc_status import DocAction
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError, InvalidActionError
from common_doc.models import Currency
from partners.models import BusinessPartner
from products.models import Sku
from roles.permissions import require_permission
from roles.services import has_permission
from warehouse.models import Locator, Lot, Warehouse

from . import services
from .models import (
    ExpenseType,
    Project,
    ProjectIssue,
    ProjectPhase,
    ProjectTask,
    ProjectLine,
    TimeExpense,
)
from .serializers import (
    ExpenseTypeSerializer,
    ExpenseTypeWriteSerializer,
    PhaseUpdateSerializer,
    PhaseWriteSerializer,
    ProjectIssueListSerializer,
    ProjectIssueSerializer,
    ProjectIssueWriteSerializer,
    ProjectLineWriteSerializer,
    ProjectListSerializer,
    ProjectSerializer,
    ProjectWriteSerializer,
    TaskUpdateSerializer,
    TaskWriteSerializer,
    TimeExpenseListSerializer,
    TimeExpenseSerializer,
    TimeExpenseWriteSerializer,
)

User = get_user_model()


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    data = serializer_class(qs[start:start + page_size], many=True).data
    return Response({
        'count': total, 'page': page, 'page_size': page_size, 'results': data,
    })


def _user(pk):
    return User.objects.filter(pk=pk).first() if pk else None


def _partner(pk):
    return BusinessPartner.objects.filter(pk=pk).first() if pk else None


def _currency(pk):
    return Currency.objects.filter(pk=pk).first() if pk else None


def _phase(project, pk):
    if not pk:
        return None
    phase = ProjectPhase.objects.filter(pk=pk, project=project).first()
    if phase is None:
        raise ValueError('阶段不存在或不属于该项目')
    return phase


def _task(project, pk):
    if not pk:
        return None
    task = ProjectTask.objects.filter(pk=pk, phase__project=project).first()
    if task is None:
        raise ValueError('任务不存在或不属于该项目')
    return task


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# 项目
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:view')
def project_list(request):
    qs = Project.objects.for_user(request.user).select_related(
        'partner', 'manager', 'currency').prefetch_related('phases')
    project_status = request.GET.get('status')
    if project_status:
        qs = qs.filter(status=project_status)
    project_type = request.GET.get('project_type')
    if project_type:
        qs = qs.filter(project_type=project_type)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    return _paginate(request, qs.order_by('-created_at'), ProjectListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:create')
def project_create(request):
    serializer = ProjectWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if not data.get('name'):
        return Response({'error': '项目名称不能为空'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        project = services.create_project(
            name=data['name'], partner=_partner(data.get('partner_id')),
            project_type=data.get('project_type') or Project.Type.TIME_MATERIAL,
            manager=_user(data.get('manager_id')),
            start_date=data.get('start_date'), end_date=data.get('end_date'),
            contract_amount=data.get('contract_amount') or 0,
            currency=_currency(data.get('currency_id')),
            note=data.get('note', ''), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(ProjectSerializer(project).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:view')
def project_detail(request, pk):
    project = Project.objects.for_user(request.user).select_related(
        'partner', 'manager', 'currency').prefetch_related(
        'phases__tasks', 'lines').filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ProjectSerializer(project).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def project_update(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProjectWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        project = services.update_project(
            project,
            name=data.get('name'),
            partner=_partner(data['partner_id']) if 'partner_id' in data else None,
            project_type=data.get('project_type'),
            manager=_user(data['manager_id']) if 'manager_id' in data else None,
            start_date=data.get('start_date'),
            end_date=data.get('end_date'),
            contract_amount=data.get('contract_amount'),
            currency=_currency(data['currency_id']) if 'currency_id' in data else None,
            note=data.get('note'),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(ProjectSerializer(project).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:status')
def project_transition(request, pk, action):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    handlers = {
        'activate': services.activate_project,
        'complete': services.complete_project,
        'cancel': services.cancel_project,
    }
    handler = handlers.get(action)
    if handler is None:
        return Response({'error': '未知操作'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        project = handler(project)
    except ValueError as exc:
        return _action_error(exc)
    return Response(ProjectSerializer(project).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:delete')
def project_delete(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_project(project)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:view')
def project_summary(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    summary = services.project_cost_summary(project)
    payload = {
        key: (str(value) if isinstance(value, Decimal) else value)
        for key, value in summary.items() if key != 'phases'
    }
    payload['phases'] = [
        {key: (str(value) if isinstance(value, Decimal) else value)
         for key, value in row.items()}
        for row in summary['phases']
    ]
    return Response(payload)


# ---------------------------------------------------------------------------
# 阶段 / 任务 / 计划行
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:view')
def project_phases(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        rows = project.phases.prefetch_related('tasks').order_by('sequence', 'id')
        from .serializers import ProjectPhaseSerializer

        return Response(ProjectPhaseSerializer(rows, many=True).data)
    if not has_permission(request.user, 'project:project:update'):
        return Response({'error': '无权限新增阶段'}, status=status.HTTP_403_FORBIDDEN)
    serializer = PhaseWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        phase = services.add_phase(
            project, name=data['name'], sequence=data.get('sequence', 10),
            planned_start=data.get('planned_start'), planned_end=data.get('planned_end'),
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    from .serializers import ProjectPhaseSerializer

    return Response(ProjectPhaseSerializer(phase).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def phase_detail(request, pk):
    phase = ProjectPhase.objects.select_related('project').filter(pk=pk).first()
    if phase is None:
        return Response({'error': '阶段不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'DELETE':
        try:
            services.delete_phase(phase)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    serializer = PhaseUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        phase = services.update_phase(phase, **serializer.validated_data)
    except ValueError as exc:
        return _action_error(exc)
    from .serializers import ProjectPhaseSerializer

    return Response(ProjectPhaseSerializer(phase).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def phase_tasks(request, pk):
    phase = ProjectPhase.objects.select_related('project').filter(pk=pk).first()
    if phase is None:
        return Response({'error': '阶段不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = TaskWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    task = services.add_task(
        phase, name=data['name'], sequence=data.get('sequence', 10),
        assignee=_user(data.get('assignee_id')),
        planned_hours=data.get('planned_hours') or 0, note=data.get('note', ''),
    )
    from .serializers import ProjectTaskSerializer

    return Response(ProjectTaskSerializer(task).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def task_detail(request, pk):
    task = ProjectTask.objects.select_related('phase__project').filter(pk=pk).first()
    if task is None:
        return Response({'error': '任务不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'DELETE':
        services.delete_task(task)
        return Response({'ok': True})
    serializer = TaskUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'assignee_id' in data:
        data['assignee'] = _user(data.pop('assignee_id'))
    task = services.update_task(task, **data)
    from .serializers import ProjectTaskSerializer

    return Response(ProjectTaskSerializer(task).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def project_lines(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProjectLineWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        phase = _phase(project, data.get('phase_id'))
        task = _task(project, data.get('task_id'))
        line = services.add_project_line(
            project, name=data['name'], line_type=data.get('line_type'),
            phase=phase, task=task, quantity=data.get('quantity') or 0,
            planned_amount=data.get('planned_amount') or 0, note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    from .serializers import ProjectLineSerializer

    return Response(ProjectLineSerializer(line).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:project:update')
def project_line_detail(request, pk):
    line = ProjectLine.objects.filter(pk=pk).first()
    if line is None:
        return Response({'error': '计划行不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_project_line(line)
    return Response({'ok': True})


# ---------------------------------------------------------------------------
# 项目领料
# ---------------------------------------------------------------------------

def _issue_lines(rows, warehouse):
    resolved = []
    for row in rows or []:
        sku = Sku.objects.select_related('product').filter(pk=row.get('sku_id')).first()
        if sku is None:
            raise ValueError(f'SKU 不存在：{row.get("sku_id")}')
        locator = None
        if row.get('locator_id'):
            locator = Locator.objects.filter(
                pk=row['locator_id'], warehouse=warehouse).first()
            if locator is None:
                raise ValueError('库位不存在或不属于领料仓库')
        lot = None
        if row.get('lot_id'):
            lot = Lot.objects.filter(pk=row['lot_id'], sku=sku).first()
            if lot is None:
                raise ValueError('批次不存在或不属于该 SKU')
        resolved.append({
            'sku': sku, 'quantity': row.get('quantity'), 'locator': locator,
            'lot': lot, 'serial_no': row.get('serial_no', ''),
            'description': row.get('description', ''),
        })
    return resolved


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:view')
def issue_list(request):
    qs = ProjectIssue.objects.for_user(request.user).select_related(
        'project', 'warehouse', 'phase', 'task', 'created_by').prefetch_related('lines')
    project_id = request.GET.get('project_id')
    if project_id:
        qs = qs.filter(project_id=project_id)
    doc_status = request.GET.get('doc_status')
    if doc_status:
        qs = qs.filter(doc_status=doc_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(doc_no__icontains=q) | Q(project__code__icontains=q)
                       | Q(project__name__icontains=q))
    return _paginate(request, qs.order_by('-doc_date', '-id'), ProjectIssueListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:create')
def issue_create(request):
    serializer = ProjectIssueWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    project = Project.objects.filter(pk=data.get('project_id')).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_400_BAD_REQUEST)
    warehouse = Warehouse.objects.filter(pk=data.get('warehouse_id')).first()
    if warehouse is None:
        return Response({'error': '领料仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        lines = _issue_lines(data.get('lines'), warehouse)
        issue = services.create_project_issue(
            project=project, warehouse=warehouse,
            doc_date=data.get('doc_date') or project.start_date,
            lines=lines, phase=_phase(project, data.get('phase_id')),
            task=_task(project, data.get('task_id')),
            description=data.get('description', ''), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(ProjectIssueSerializer(issue).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:view')
def issue_detail(request, pk):
    issue = ProjectIssue.objects.for_user(request.user).select_related(
        'project', 'warehouse', 'phase', 'task', 'created_by').prefetch_related(
        'lines__sku__product').filter(pk=pk).first()
    if issue is None:
        return Response({'error': '领料单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ProjectIssueSerializer(issue).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:update')
def issue_update(request, pk):
    issue = ProjectIssue.objects.filter(pk=pk).first()
    if issue is None:
        return Response({'error': '领料单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProjectIssueWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        warehouse = issue.warehouse
        if data.get('warehouse_id'):
            warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
            if warehouse is None:
                raise ValueError('领料仓库不存在')
        lines = None
        if 'lines' in data:
            lines = _issue_lines(data.get('lines'), warehouse)
        issue = services.update_project_issue(
            issue,
            doc_date=data.get('doc_date'), warehouse=warehouse if 'warehouse_id' in data else None,
            phase=_phase(issue.project, data['phase_id']) if 'phase_id' in data else None,
            task=_task(issue.project, data['task_id']) if 'task_id' in data else None,
            description=data.get('description'), lines=lines,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(ProjectIssueSerializer(issue).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:status')
def issue_action(request, pk, action):
    issue = ProjectIssue.objects.filter(pk=pk).first()
    if issue is None:
        return Response({'error': '领料单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if action not in (DocAction.COMPLETE, DocAction.VOID):
        return Response({'error': '未知操作'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        issue = apply_action(issue, action, operator=request.user)
    except (DocActionError, InvalidActionError, ValueError) as exc:
        return _action_error(exc)
    return Response(ProjectIssueSerializer(issue).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:issue:delete')
def issue_delete(request, pk):
    issue = ProjectIssue.objects.filter(pk=pk).first()
    if issue is None:
        return Response({'error': '领料单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_project_issue(issue)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


# ---------------------------------------------------------------------------
# 费用类型
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:expensetype:view')
def expense_type_list(request):
    qs = ExpenseType.objects.all()
    if request.GET.get('is_active') in ('true', '1'):
        qs = qs.filter(is_active=True)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    return _paginate(request, qs.order_by('code'), ExpenseTypeSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:expensetype:manage')
def expense_type_create(request):
    serializer = ExpenseTypeWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if not data.get('code') or not data.get('name'):
        return Response({'error': '编码与名称不能为空'}, status=status.HTTP_400_BAD_REQUEST)
    if ExpenseType.objects.filter(code=data['code'].strip()).exists():
        return Response({'error': '费用类型编码已存在'}, status=status.HTTP_400_BAD_REQUEST)
    obj = ExpenseType.objects.create(
        code=data['code'].strip(), name=data['name'].strip(),
        unit=data.get('unit') or ExpenseType.Unit.HOUR,
        default_rate=data.get('default_rate') or 0,
        is_billable=data.get('is_billable', True),
        is_active=data.get('is_active', True), note=data.get('note', ''),
    )
    return Response(ExpenseTypeSerializer(obj).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:expensetype:manage')
def expense_type_detail(request, pk):
    obj = ExpenseType.objects.filter(pk=pk).first()
    if obj is None:
        return Response({'error': '费用类型不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'DELETE':
        if obj.lines.exists():
            return Response({'error': '费用类型已被使用，不能删除'},
                            status=status.HTTP_400_BAD_REQUEST)
        obj.delete()
        return Response({'ok': True})
    serializer = ExpenseTypeWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    for key in ('name', 'unit', 'default_rate', 'is_billable', 'is_active', 'note'):
        if key in data:
            setattr(obj, key, data[key])
    obj.save()
    return Response(ExpenseTypeSerializer(obj).data)


# ---------------------------------------------------------------------------
# 工时费用
# ---------------------------------------------------------------------------

def _expense_lines(rows, project):
    resolved = []
    for row in rows or []:
        expense_type = ExpenseType.objects.filter(pk=row.get('expense_type_id')).first()
        if expense_type is None:
            raise ValueError(f'费用类型不存在：{row.get("expense_type_id")}')
        task = _task(project, row.get('task_id'))
        resolved.append({
            'expense_type': expense_type, 'task': task,
            'work_date': row.get('work_date'), 'hours': row.get('hours') or 0,
            'rate': row.get('rate'), 'amount': row.get('amount'),
            'note': row.get('note', ''),
        })
    return resolved


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:view')
def time_expense_list(request):
    qs = TimeExpense.objects.for_user(request.user).select_related(
        'employee', 'project', 'phase', 'task', 'payable', 'created_by',
    ).prefetch_related('lines')
    project_id = request.GET.get('project_id')
    if project_id:
        qs = qs.filter(project_id=project_id)
    employee_id = request.GET.get('employee_id')
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    doc_status = request.GET.get('doc_status')
    if doc_status:
        qs = qs.filter(doc_status=doc_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(doc_no__icontains=q) | Q(project__code__icontains=q)
                       | Q(project__name__icontains=q))
    return _paginate(request, qs.order_by('-doc_date', '-id'), TimeExpenseListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:create')
def time_expense_create(request):
    serializer = TimeExpenseWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    project = Project.objects.filter(pk=data.get('project_id')).first()
    if project is None:
        return Response({'error': '项目不存在'}, status=status.HTTP_400_BAD_REQUEST)
    employee = _user(data.get('employee_id')) or request.user
    try:
        lines = _expense_lines(data.get('lines'), project)
        doc = services.create_time_expense(
            employee=employee, project=project,
            doc_date=data.get('doc_date') or project.start_date,
            lines=lines, phase=_phase(project, data.get('phase_id')),
            task=_task(project, data.get('task_id')),
            description=data.get('description', ''), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(TimeExpenseSerializer(doc).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:view')
def time_expense_detail(request, pk):
    doc = TimeExpense.objects.for_user(request.user).select_related(
        'employee', 'project', 'phase', 'task', 'payable', 'created_by',
    ).prefetch_related('lines__expense_type').filter(pk=pk).first()
    if doc is None:
        return Response({'error': '工时费用单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(TimeExpenseSerializer(doc).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:update')
def time_expense_update(request, pk):
    doc = TimeExpense.objects.filter(pk=pk).first()
    if doc is None:
        return Response({'error': '工时费用单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = TimeExpenseWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        lines = None
        if 'lines' in data:
            lines = _expense_lines(data.get('lines'), doc.project)
        doc = services.update_time_expense(
            doc, doc_date=data.get('doc_date'),
            phase=_phase(doc.project, data['phase_id']) if 'phase_id' in data else None,
            task=_task(doc.project, data['task_id']) if 'task_id' in data else None,
            description=data.get('description'), lines=lines,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(TimeExpenseSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:status')
def time_expense_action(request, pk, action):
    doc = TimeExpense.objects.filter(pk=pk).first()
    if doc is None:
        return Response({'error': '工时费用单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if action not in (DocAction.COMPLETE, DocAction.VOID):
        return Response({'error': '未知操作'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        doc = apply_action(doc, action, operator=request.user)
    except (DocActionError, InvalidActionError, ValueError) as exc:
        return _action_error(exc)
    return Response(TimeExpenseSerializer(doc).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:timeexpense:delete')
def time_expense_delete(request, pk):
    doc = TimeExpense.objects.filter(pk=pk).first()
    if doc is None:
        return Response({'error': '工时费用单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_time_expense(doc)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})
