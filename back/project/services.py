"""项目服务（M4-2）：项目树、项目领料出库与成本归集、工时费用转应付。"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.services import next_number
from partners.models import BusinessPartner
from roles.data_scope import scope_kwargs
from warehouse.services import record_movement

from .models import (
    ExpenseType,
    Project,
    ProjectIssue,
    ProjectIssueLine,
    ProjectLine,
    ProjectPhase,
    ProjectTask,
    TimeExpense,
    TimeExpenseLine,
)

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 项目 / 阶段 / 任务 / 计划行
# ---------------------------------------------------------------------------

@transaction.atomic
def create_project(*, name, partner=None, project_type=Project.Type.TIME_MATERIAL,
                   manager=None, start_date=None, end_date=None,
                   contract_amount=0, currency=None, note='', operator=None):
    name = (name or '').strip()
    if not name:
        raise ValueError('项目名称不能为空')
    if start_date and end_date and start_date > end_date:
        raise ValueError('结束日期不能早于开始日期')
    if _money(contract_amount) < 0:
        raise ValueError('合同金额不能为负')
    project = Project.objects.create(
        code=next_number('project'), name=name[:150], partner=partner,
        project_type=project_type, manager=manager, start_date=start_date,
        end_date=end_date, contract_amount=_money(contract_amount),
        currency=currency, note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Project, operator),
    )
    return project


def update_project(project, *, name=None, partner=None, project_type=None,
                   manager=None, start_date=None, end_date=None,
                   contract_amount=None, currency=None, note=None):
    if project.status in (Project.Status.COMPLETED, Project.Status.CANCELLED):
        raise ValueError('已完成/已取消的项目不能编辑')
    if name is not None:
        name = name.strip()
        if not name:
            raise ValueError('项目名称不能为空')
        project.name = name[:150]
    if partner is not None:
        project.partner = partner
    if project_type is not None:
        project.project_type = project_type
    if manager is not None:
        project.manager = manager
    if start_date is not None:
        project.start_date = start_date
    if end_date is not None:
        project.end_date = end_date
    if contract_amount is not None:
        amount = _money(contract_amount)
        if amount < 0:
            raise ValueError('合同金额不能为负')
        project.contract_amount = amount
    if currency is not None:
        project.currency = currency
    if note is not None:
        project.note = note[:300]
    if project.start_date and project.end_date and project.start_date > project.end_date:
        raise ValueError('结束日期不能早于开始日期')
    project.save()
    return project


def _transition_project(project, allowed, target, message):
    if project.status not in allowed:
        raise ValueError(f'当前状态（{project.get_status_display()}）不能{message}')
    project.status = target
    return project


@transaction.atomic
def activate_project(project):
    project = Project.objects.select_for_update().get(pk=project.pk)
    _transition_project(project, (Project.Status.DRAFT,), Project.Status.ACTIVE, '启动')
    project.save(update_fields=['status', 'updated_at'])
    return project


@transaction.atomic
def complete_project(project):
    project = Project.objects.select_for_update().get(pk=project.pk)
    _transition_project(project, (Project.Status.ACTIVE,), Project.Status.COMPLETED, '完成')
    open_issues = project.issues.exclude(doc_status__in=('CO', 'VO', 'RE')).exists()
    open_expenses = project.time_expenses.exclude(doc_status__in=('CO', 'VO', 'RE')).exists()
    if open_issues or open_expenses:
        raise ValueError('存在未完成的领料/工时费用单，不能完成项目')
    project.status = Project.Status.COMPLETED
    project.completed_at = timezone.now()
    project.save(update_fields=['status', 'completed_at', 'updated_at'])
    return project


@transaction.atomic
def cancel_project(project):
    project = Project.objects.select_for_update().get(pk=project.pk)
    if project.status == Project.Status.COMPLETED:
        raise ValueError('已完成的项目不能取消')
    if project.status == Project.Status.CANCELLED:
        raise ValueError('项目已取消')
    if project.issues.filter(doc_status='CO').exists() or project.time_expenses.filter(
        doc_status='CO',
    ).exists():
        raise ValueError('项目已有已归集成本，不能取消')
    project.status = Project.Status.CANCELLED
    project.cancelled_at = timezone.now()
    project.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    return project


@transaction.atomic
def delete_project(project):
    project = Project.objects.select_for_update().get(pk=project.pk)
    if project.status != Project.Status.DRAFT:
        raise ValueError('仅草稿项目可删除')
    if project.issues.exists() or project.time_expenses.exists():
        raise ValueError('项目存在领料/工时费用单，不能删除')
    project.delete()


def _check_phase(project, phase):
    if phase is not None and phase.project_id != project.id:
        raise ValueError('阶段不属于该项目')


def _check_task(project, task):
    if task is not None and task.phase.project_id != project.id:
        raise ValueError('任务不属于该项目')


@transaction.atomic
def add_phase(project, *, name, sequence=10, planned_start=None, planned_end=None, note=''):
    name = (name or '').strip()
    if not name:
        raise ValueError('阶段名称不能为空')
    if planned_start and planned_end and planned_start > planned_end:
        raise ValueError('计划结束不能早于计划开始')
    if project.phases.filter(name=name[:100]).exists():
        raise ValueError('阶段名称已存在')
    return ProjectPhase.objects.create(
        project=project, name=name[:100], sequence=sequence,
        planned_start=planned_start, planned_end=planned_end, note=(note or '')[:300],
    )


def update_phase(phase, **fields):
    name = (fields.get('name') or '').strip() if 'name' in fields else None
    if name is not None:
        if not name:
            raise ValueError('阶段名称不能为空')
        if phase.project.phases.exclude(pk=phase.pk).filter(name=name[:100]).exists():
            raise ValueError('阶段名称已存在')
        fields['name'] = name[:100]
    for key in ('name', 'sequence', 'status', 'planned_start', 'planned_end', 'note'):
        if key in fields and fields[key] is not None:
            setattr(phase, key, fields[key])
    phase.save()
    return phase


def delete_phase(phase):
    if phase.tasks.exists():
        raise ValueError('阶段下存在任务，不能删除')
    phase.delete()


@transaction.atomic
def add_task(phase, *, name, sequence=10, assignee=None, planned_hours=0, note=''):
    name = (name or '').strip()
    if not name:
        raise ValueError('任务名称不能为空')
    if Decimal(planned_hours or 0) < 0:
        raise ValueError('计划工时不能为负')
    return ProjectTask.objects.create(
        phase=phase, name=name[:100], sequence=sequence, assignee=assignee,
        planned_hours=planned_hours, note=(note or '')[:300],
    )


def update_task(task, **fields):
    for key in ('name', 'sequence', 'assignee', 'planned_hours', 'status', 'note'):
        if key in fields and fields[key] is not None:
            setattr(task, key, fields[key])
    task.save()
    return task


def delete_task(task):
    task.delete()


@transaction.atomic
def add_project_line(project, *, name, line_type=ProjectLine.Type.BUDGET,
                     phase=None, task=None, quantity=0, planned_amount=0, note=''):
    name = (name or '').strip()
    if not name:
        raise ValueError('计划行名称不能为空')
    _check_phase(project, phase)
    _check_task(project, task)
    return ProjectLine.objects.create(
        project=project, phase=phase, task=task, line_type=line_type, name=name[:150],
        quantity=quantity, planned_amount=_money(planned_amount), note=(note or '')[:300],
    )


def delete_project_line(line):
    line.delete()


# ---------------------------------------------------------------------------
# 项目领料
# ---------------------------------------------------------------------------

def _resolve_issue_lines(lines):
    if not lines:
        raise ValueError('领料单至少需要一行明细')
    resolved = []
    for entry in lines:
        sku = entry.get('sku')
        if sku is None:
            raise ValueError('领料行必须指定 SKU')
        try:
            quantity = int(entry.get('quantity'))
        except (TypeError, ValueError):
            raise ValueError('领料数量必须为正整数')
        if quantity <= 0:
            raise ValueError('领料数量必须大于 0')
        resolved.append({
            'sku': sku, 'quantity': quantity,
            'locator': entry.get('locator'), 'lot': entry.get('lot'),
            'serial_no': (entry.get('serial_no') or '')[:1000],
            'description': (entry.get('description') or '')[:300],
        })
    return resolved


@transaction.atomic
def create_project_issue(*, project, warehouse, doc_date, lines,
                         phase=None, task=None, description='', operator=None):
    if project.status != Project.Status.ACTIVE:
        raise ValueError('仅进行中的项目可以领料')
    _check_phase(project, phase)
    _check_task(project, task)
    resolved = _resolve_issue_lines(lines)
    doc = ProjectIssue.objects.create(
        doc_no=next_number('project_issue'), project=project, phase=phase, task=task,
        warehouse=warehouse, doc_date=doc_date, description=(description or '')[:300],
        created_by=operator, **scope_kwargs(ProjectIssue, operator),
    )
    for index, entry in enumerate(resolved, start=1):
        ProjectIssueLine.objects.create(
            issue=doc, line_no=index, sku=entry['sku'], quantity=entry['quantity'],
            locator=entry['locator'], lot=entry['lot'],
            serial_no=entry['serial_no'], description=entry['description'],
        )
    return doc


@transaction.atomic
def update_project_issue(issue, *, doc_date=None, warehouse=None, phase=None,
                         task=None, description=None, lines=None):
    if issue.doc_status != 'DR':
        raise ValueError('仅草稿状态的领料单可以编辑')
    if doc_date is not None:
        issue.doc_date = doc_date
    if warehouse is not None:
        issue.warehouse = warehouse
    if phase is not None:
        _check_phase(issue.project, phase)
        issue.phase = phase
    if task is not None:
        _check_task(issue.project, task)
        issue.task = task
    if description is not None:
        issue.description = description[:300]
    if lines is not None:
        resolved = _resolve_issue_lines(lines)
        issue.lines.all().delete()
        for index, entry in enumerate(resolved, start=1):
            ProjectIssueLine.objects.create(
                issue=issue, line_no=index, sku=entry['sku'], quantity=entry['quantity'],
                locator=entry['locator'], lot=entry['lot'],
                serial_no=entry['serial_no'], description=entry['description'],
            )
    issue.save()
    return issue


@transaction.atomic
def delete_project_issue(issue):
    issue = ProjectIssue.objects.select_for_update().get(pk=issue.pk)
    if issue.doc_status != 'DR':
        raise ValueError('仅草稿状态的领料单可以删除')
    issue.delete()


def validate_project_issue(issue):
    if not issue.lines.exists():
        raise ValueError('领料单至少需要一行明细')
    if issue.project.status != Project.Status.ACTIVE:
        raise ValueError('仅进行中的项目可以领料')
    for line in issue.lines.select_related('sku', 'locator', 'lot'):
        if line.quantity <= 0:
            raise ValueError(f'领料数量必须大于 0：{line.sku.code}')
        if line.locator is not None and line.locator.warehouse_id != issue.warehouse_id:
            raise ValueError(f'库位不属于领料仓库：{line.locator.code}')


@transaction.atomic
def apply_project_issue(issue, operator=None):
    """完成领料：逐行出库，按成本引擎回填单位成本/金额并汇总。"""
    issue = ProjectIssue.objects.select_for_update().get(pk=issue.pk)
    total = Decimal('0.00')
    for line in issue.lines.select_related('sku', 'locator', 'lot').order_by('line_no', 'id'):
        movement = record_movement(
            sku=line.sku, warehouse=issue.warehouse, biz_type='project_issue',
            quantity=-line.quantity, biz_ref=issue.doc_no, operator=operator,
            remark=issue.description, locator=line.locator, lot=line.lot,
            serial_no=line.serial_no,
        )
        unit_cost = movement.unit_cost or Decimal('0')
        amount = _money(Decimal(line.quantity) * unit_cost)
        line.unit_cost = unit_cost
        line.amount = amount
        line.save(update_fields=['unit_cost', 'amount'])
        total += amount
    issue.total_cost = _money(total)
    issue.completed_at = timezone.now()
    issue.save(update_fields=['total_cost', 'completed_at', 'updated_at'])
    return issue


@transaction.atomic
def reverse_project_issue(issue, operator=None, reason='冲销'):
    """冲销领料：按行退回库存并红冲分录（未过账时仅退库存）。"""
    issue = ProjectIssue.objects.select_for_update().get(pk=issue.pk)
    if issue.completed_at is None:
        return issue
    for line in issue.lines.select_related('sku', 'locator', 'lot').order_by('line_no', 'id'):
        record_movement(
            sku=line.sku, warehouse=issue.warehouse, biz_type='reverse',
            quantity=line.quantity, biz_ref=issue.doc_no, unit_cost=line.unit_cost,
            operator=operator, remark=f'{reason}退回 {issue.doc_no}',
            locator=line.locator, lot=line.lot, serial_no=line.serial_no,
        )
    issue.completed_at = None
    issue.total_cost = Decimal('0.00')
    issue.save(update_fields=['completed_at', 'total_cost', 'updated_at'])
    from .posting import reverse_project_issue_fact

    reverse_project_issue_fact(issue)
    return issue


def project_cost_summary(project):
    """项目成本汇总：合同额、材料、工时、合计、毛利与阶段明细。"""
    material = _money(project.material_cost())
    labor = _money(project.labor_cost())
    total = _money(material + labor)
    contract = _money(project.contract_amount)
    phase_rows = []
    for phase in project.phases.order_by('sequence', 'id'):
        phase_material = _money(
            project.issues.filter(doc_status='CO', phase=phase).aggregate(
                total=Sum('total_cost'))['total'] or 0
        )
        phase_labor = _money(
            project.time_expenses.filter(doc_status='CO', phase=phase).aggregate(
                total=Sum('total_amount'))['total'] or 0
        )
        phase_rows.append({
            'id': phase.id, 'name': phase.name,
            'material_cost': phase_material, 'labor_cost': phase_labor,
            'total_cost': _money(phase_material + phase_labor),
        })
    return {
        'contract_amount': contract,
        'material_cost': material,
        'labor_cost': labor,
        'total_cost': total,
        'margin': _money(contract - total),
        'planned_amount': _money(
            project.lines.aggregate(total=Sum('planned_amount'))['total'] or 0
        ),
        'issue_count': project.issues.filter(doc_status='CO').count(),
        'time_expense_count': project.time_expenses.filter(doc_status='CO').count(),
        'phases': phase_rows,
    }


# ---------------------------------------------------------------------------
# 工时费用
# ---------------------------------------------------------------------------

def ensure_employee_partner(user):
    """员工作为工时费用应付往来单位（复用 EMPLOYEE 类型，按用户唯一）。"""
    marker = f'项目工时费用往来（{user.username}）'
    partner = BusinessPartner.objects.filter(
        type=BusinessPartner.Type.EMPLOYEE, note=marker,
    ).first()
    if partner is not None:
        return partner
    name = user.get_full_name() or user.username
    return BusinessPartner.objects.create(
        type=BusinessPartner.Type.EMPLOYEE, name=name, credit_days=0, note=marker,
    )


def _resolve_expense_lines(lines):
    if not lines:
        raise ValueError('工时费用单至少需要一行明细')
    resolved = []
    for entry in lines:
        expense_type = entry.get('expense_type')
        if expense_type is None:
            raise ValueError('工时费用行必须指定费用类型')
        try:
            hours = Decimal(entry.get('hours') or 0)
        except (TypeError, ValueError, ArithmeticError):
            raise ValueError('工时必须为数字')
        if hours < 0:
            raise ValueError('工时不能为负')
        rate = entry.get('rate')
        rate = Decimal(rate) if rate not in (None, '') else Decimal(expense_type.default_rate or 0)
        if rate < 0:
            raise ValueError('费率不能为负')
        amount = entry.get('amount')
        if amount in (None, ''):
            amount = _money(hours * rate)
        else:
            amount = _money(amount)
        if amount < 0:
            raise ValueError('金额不能为负')
        if hours <= 0 and amount <= 0:
            raise ValueError('工时或金额必须大于 0')
        resolved.append({
            'expense_type': expense_type, 'task': entry.get('task'),
            'work_date': entry.get('work_date'), 'hours': hours,
            'rate': rate, 'amount': amount, 'note': (entry.get('note') or '')[:300],
        })
    return resolved


@transaction.atomic
def create_time_expense(*, employee, project, doc_date, lines, phase=None, task=None,
                        description='', operator=None):
    if project.status != Project.Status.ACTIVE:
        raise ValueError('仅进行中的项目可以登记工时费用')
    _check_phase(project, phase)
    _check_task(project, task)
    resolved = _resolve_expense_lines(lines)
    doc = TimeExpense.objects.create(
        doc_no=next_number('time_expense'), employee=employee, project=project,
        phase=phase, task=task, doc_date=doc_date,
        description=(description or '')[:300], created_by=operator,
        **scope_kwargs(TimeExpense, operator),
    )
    for index, entry in enumerate(resolved, start=1):
        task_row = entry['task']
        if task_row is not None:
            _check_task(project, task_row)
        TimeExpenseLine.objects.create(
            time_expense=doc, line_no=index, expense_type=entry['expense_type'],
            task=task_row, work_date=entry['work_date'] or doc_date,
            hours=entry['hours'], rate=entry['rate'], amount=entry['amount'],
            note=entry['note'],
        )
    _refresh_totals(doc)
    return doc


def _refresh_totals(doc):
    agg = doc.lines.aggregate(hours=Sum('hours'), amount=Sum('amount'))
    doc.total_hours = Decimal(agg['hours'] or 0)
    doc.total_amount = _money(agg['amount'] or 0)
    doc.save(update_fields=['total_hours', 'total_amount', 'updated_at'])
    return doc


@transaction.atomic
def update_time_expense(doc, *, doc_date=None, phase=None, task=None,
                        description=None, lines=None):
    if doc.doc_status != 'DR':
        raise ValueError('仅草稿状态的工时费用单可以编辑')
    if doc_date is not None:
        doc.doc_date = doc_date
    if phase is not None:
        _check_phase(doc.project, phase)
        doc.phase = phase
    if task is not None:
        _check_task(doc.project, task)
        doc.task = task
    if description is not None:
        doc.description = description[:300]
    if lines is not None:
        resolved = _resolve_expense_lines(lines)
        doc.lines.all().delete()
        for index, entry in enumerate(resolved, start=1):
            TimeExpenseLine.objects.create(
                time_expense=doc, line_no=index, expense_type=entry['expense_type'],
                task=entry['task'], work_date=entry['work_date'] or doc.doc_date,
                hours=entry['hours'], rate=entry['rate'], amount=entry['amount'],
                note=entry['note'],
            )
    doc.save()
    _refresh_totals(doc)
    return doc


@transaction.atomic
def delete_time_expense(doc):
    doc = TimeExpense.objects.select_for_update().get(pk=doc.pk)
    if doc.doc_status != 'DR':
        raise ValueError('仅草稿状态的工时费用单可以删除')
    doc.delete()


def validate_time_expense(doc):
    if not doc.lines.exists():
        raise ValueError('工时费用单至少需要一行明细')
    if doc.project.status != Project.Status.ACTIVE:
        raise ValueError('仅进行中的项目可以登记工时费用')
    if doc.total_amount <= 0:
        raise ValueError('工时费用金额必须大于 0')


@transaction.atomic
def apply_time_expense(doc, operator=None):
    """完成工时费用：生成员工应付并挂接（分录由过账适配器生成）。"""
    doc = TimeExpense.objects.select_for_update().get(pk=doc.pk)
    if doc.payable_id is not None:
        return doc
    if doc.total_amount <= 0:
        raise ValueError('工时费用金额必须大于 0')
    partner = ensure_employee_partner(doc.employee)
    due_date = (doc.doc_date or timezone.localdate()) + timedelta(
        days=int(partner.credit_days or 0))
    from finance.models import Payable

    payable = Payable.objects.create(
        code=next_number('payable'), partner=partner,
        amount=doc.total_amount, due_date=due_date,
        note=f'项目工时费用 {doc.doc_no}（{doc.project.code}）',
    )
    doc.payable = payable
    doc.completed_at = timezone.now()
    doc.save(update_fields=['payable', 'completed_at', 'updated_at'])
    return doc


@transaction.atomic
def reverse_time_expense(doc, operator=None):
    """冲销工时费用：未付款的应付随之删除，已过账分录红冲。"""
    doc = TimeExpense.objects.select_for_update().get(pk=doc.pk)
    if doc.payable_id is not None:
        payable = doc.payable
        if payable.paid_amount > 0:
            raise ValueError('工时费用应付已发生付款，不能冲销')
        doc.payable = None
        doc.save(update_fields=['payable', 'updated_at'])
        payable.delete()
    doc.completed_at = None
    doc.save(update_fields=['completed_at', 'updated_at'])
    from .posting import reverse_time_expense_fact

    reverse_time_expense_fact(doc)
    return doc
