"""HR 服务（M4-7）：职类/职位/任职/薪资项与薪资单生成、应付与冲销。"""
import calendar
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs

from .models import (
    Job,
    JobAssignment,
    JobCategory,
    Payroll,
    PayrollLine,
    PayrollLineItem,
    PayrollType,
)

MONEY = Decimal('0.01')
ZERO = Decimal('0.00')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _parse_period(period):
    try:
        parsed = datetime.strptime((period or '').strip(), '%Y%m')
    except ValueError:
        raise ValueError('薪资期间格式应为 YYYYMM')
    return parsed.year, parsed.month


def period_range(period):
    year, month = _parse_period(period)
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


# ---------------------------------------------------------------------------
# 职类 / 职位 / 任职
# ---------------------------------------------------------------------------

@transaction.atomic
def create_job_category(*, code, name, description=''):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('职类编码与名称不能为空')
    if JobCategory.objects.filter(code=code).exists():
        raise ValueError('职类编码已存在')
    return JobCategory.objects.create(
        code=code, name=name.strip()[:100], description=(description or '')[:300])


@transaction.atomic
def update_job_category(category, **fields):
    category = JobCategory.objects.select_for_update().get(pk=category.pk)
    for field in ('name', 'description', 'is_active'):
        if field in fields:
            setattr(category, field, fields[field])
    category.save()
    return category


@transaction.atomic
def delete_job_category(category):
    if category.jobs.exists():
        raise ValueError('职类下存在职位，不能删除')
    category.delete()


@transaction.atomic
def create_job(*, code, name, category=None, description=''):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('职位编码与名称不能为空')
    if Job.objects.filter(code=code).exists():
        raise ValueError('职位编码已存在')
    return Job.objects.create(
        code=code, name=name.strip()[:100], category=category,
        description=(description or '')[:300])


@transaction.atomic
def update_job(job, **fields):
    job = Job.objects.select_for_update().get(pk=job.pk)
    for field in ('name', 'category', 'description', 'is_active'):
        if field in fields:
            setattr(job, field, fields[field])
    job.save()
    return job


@transaction.atomic
def delete_job(job):
    if job.assignments.exists():
        raise ValueError('职位已有任职记录，不能删除')
    job.delete()


@transaction.atomic
def create_assignment(*, employee, job, start_date=None, end_date=None,
                      is_primary=True, salary=0, note=''):
    if employee is None or job is None:
        raise ValueError('员工与职位不能为空')
    start_date = start_date or timezone.localdate()
    if end_date and end_date < start_date:
        raise ValueError('任职结束不能早于开始')
    if is_primary and JobAssignment.objects.filter(
        employee=employee, is_primary=True,
    ).exclude(end_date__lt=start_date).exists():
        raise ValueError('该员工已有主职任职，请先结束原任职')
    salary = _money(salary)
    if salary < 0:
        raise ValueError('月度基本工资不能为负')
    return JobAssignment.objects.create(
        employee=employee, job=job, start_date=start_date, end_date=end_date,
        is_primary=bool(is_primary), salary=salary, note=(note or '')[:300],
    )


@transaction.atomic
def end_assignment(assignment, end_date=None):
    assignment = JobAssignment.objects.select_for_update().get(pk=assignment.pk)
    end_date = end_date or timezone.localdate()
    if end_date < assignment.start_date:
        raise ValueError('结束日期不能早于任职开始')
    assignment.end_date = end_date
    assignment.save(update_fields=['end_date', 'updated_at'])
    return assignment


# ---------------------------------------------------------------------------
# 薪资项
# ---------------------------------------------------------------------------

@transaction.atomic
def create_payroll_type(*, code, name, type=PayrollType.Type.EARNING,
                        default_amount=0, taxable=True, sort_order=0):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('薪资项编码与名称不能为空')
    if type not in PayrollType.Type.values:
        raise ValueError('薪资项类型不合法')
    if PayrollType.objects.filter(code=code).exists():
        raise ValueError('薪资项编码已存在')
    return PayrollType.objects.create(
        code=code, name=name.strip()[:100], type=type,
        default_amount=_money(default_amount), taxable=bool(taxable),
        sort_order=int(sort_order or 0),
    )


@transaction.atomic
def update_payroll_type(payroll_type, **fields):
    payroll_type = PayrollType.objects.select_for_update().get(pk=payroll_type.pk)
    for field in ('name', 'type', 'default_amount', 'taxable', 'sort_order', 'is_active'):
        if field in fields:
            setattr(payroll_type, field, fields[field])
    if payroll_type.type not in PayrollType.Type.values:
        raise ValueError('薪资项类型不合法')
    payroll_type.default_amount = _money(payroll_type.default_amount)
    payroll_type.save()
    return payroll_type


# ---------------------------------------------------------------------------
# 薪资单
# ---------------------------------------------------------------------------

@transaction.atomic
def generate_payroll(period, *, doc_date=None, include_defaults=True,
                     extra_items=None, operator=None, note='',
                     apply_attendance=False, apply_iit=False):
    """按期间内主职任职生成薪资单；extra_items=[{employee_id, payroll_type_id, amount}]。

    apply_attendance=True 时按月度考勤汇总追加加班费/缺勤扣款；
    apply_iit=True 时按累计预扣法计算本月个税（含七项专项附加扣除）。
    """
    start, end = period_range(period)
    if Payroll.objects.filter(period=period).exists():
        raise ValueError(f'期间 {period} 已存在薪资单')
    assignments = JobAssignment.objects.select_related('employee', 'job').filter(
        start_date__lte=end,
    ).filter(models_Q_end(end)).order_by('employee_id', '-is_primary', '-start_date')
    # 每位员工取一条主职（没有主职取最近一条）
    picked = {}
    for assignment in assignments:
        if assignment.employee_id in picked:
            continue
        if assignment.is_primary or assignment.employee_id not in picked:
            picked[assignment.employee_id] = assignment
    if not picked:
        raise ValueError('期间内没有任职记录，无法生成薪资单')

    payroll = Payroll.objects.create(
        code=next_number('payroll'), period=period,
        doc_date=doc_date or end, created_by=operator,
        note=(note or '')[:300], **scope_kwargs(Payroll, operator),
    )
    types = list(PayrollType.objects.filter(is_active=True).order_by('sort_order', 'code'))
    extra = list(extra_items or [])
    attendance_rule = None
    if apply_attendance:
        from . import attendance as attendance_service

        attendance_rule = attendance_service.get_rule()
    generated_types = {}
    total_gross = ZERO
    total_deduction = ZERO
    for index, (employee_id, assignment) in enumerate(picked.items(), start=1):
        line = PayrollLine.objects.create(
            payroll=payroll, line_no=index, employee_id=employee_id,
            job=assignment.job, base_salary=assignment.salary,
        )
        gross = _money(assignment.salary)
        # 基本工资视为计税收入
        taxable_income = _money(assignment.salary)
        deductions = ZERO
        if include_defaults:
            for payroll_type in types:
                if payroll_type.default_amount <= 0:
                    continue
                PayrollLineItem.objects.create(
                    line=line, payroll_type=payroll_type,
                    amount=payroll_type.default_amount)
                if payroll_type.type == PayrollType.Type.EARNING:
                    gross += payroll_type.default_amount
                    if payroll_type.taxable:
                        taxable_income += payroll_type.default_amount
                else:
                    deductions += payroll_type.default_amount
        for row in extra:
            if int(row.get('employee_id') or 0) != employee_id:
                continue
            payroll_type = PayrollType.objects.filter(
                pk=row.get('payroll_type_id')).first()
            if payroll_type is None:
                raise ValueError('附加薪资项不存在')
            amount = _money(row.get('amount'))
            if amount < 0:
                raise ValueError('薪资项金额不能为负')
            PayrollLineItem.objects.create(
                line=line, payroll_type=payroll_type, amount=amount,
                note=(row.get('note') or '')[:200])
            if payroll_type.type == PayrollType.Type.EARNING:
                gross += amount
                if payroll_type.taxable:
                    taxable_income += amount
            else:
                deductions += amount
        if apply_attendance:
            from . import attendance as attendance_service

            summary = attendance_service.ensure_summary(employee_id, period)
            overtime_amount = attendance_service.overtime_pay(
                summary, assignment.salary, attendance_rule)
            if overtime_amount > 0:
                ot_type = _ensure_payroll_type(
                    generated_types, 'OT', '加班费', PayrollType.Type.EARNING)
                PayrollLineItem.objects.create(
                    line=line, payroll_type=ot_type, amount=overtime_amount,
                    note=f'加班 {summary.overtime_hours} 小时')
                gross += overtime_amount
                if ot_type.taxable:
                    taxable_income += overtime_amount
            absence_amount = attendance_service.absence_deduction(
                summary, assignment.salary, attendance_rule)
            if absence_amount > 0:
                absence_type = _ensure_payroll_type(
                    generated_types, 'ABSENCE', '缺勤扣款', PayrollType.Type.DEDUCTION)
                PayrollLineItem.objects.create(
                    line=line, payroll_type=absence_type, amount=absence_amount,
                    note=f'缺勤 {summary.absent_days} 天')
                deductions += absence_amount
        gross = gross.quantize(MONEY)
        taxable_income = taxable_income.quantize(MONEY)
        tax_fields = {}
        if apply_iit:
            from . import tax as tax_service

            iit = tax_service.compute_iit(employee_id, period, taxable_income)
            if iit['tax_amount'] > 0:
                iit_type = _ensure_payroll_type(
                    generated_types, 'IIT', '个人所得税',
                    PayrollType.Type.DEDUCTION, taxable=False)
                PayrollLineItem.objects.create(
                    line=line, payroll_type=iit_type, amount=iit['tax_amount'],
                    note='累计预扣法')
                deductions += iit['tax_amount']
            tax_fields = {
                'taxable_income': iit['taxable_income'],
                'tax_amount': iit['tax_amount'],
                'cumulative_taxable': iit['cumulative_taxable'],
                'cumulative_tax': iit['cumulative_tax'],
                'special_deduction': iit['monthly_special_deduction'],
            }
        deductions = deductions.quantize(MONEY)
        net = (gross - deductions).quantize(MONEY)
        if net < 0:
            raise ValueError('实发工资不能为负')
        line.gross = gross
        line.deductions = deductions
        line.net_pay = net
        if apply_iit:
            for field, value in tax_fields.items():
                setattr(line, field, value)
        else:
            line.taxable_income = taxable_income
        line.save(update_fields=[
            'gross', 'deductions', 'net_pay', 'taxable_income', 'tax_amount',
            'cumulative_taxable', 'cumulative_tax', 'special_deduction',
        ])
        total_gross += gross
        total_deduction += deductions
    payroll.total_gross = total_gross.quantize(MONEY)
    payroll.total_deduction = total_deduction.quantize(MONEY)
    payroll.total_net = (total_gross - total_deduction).quantize(MONEY)
    payroll.line_count = len(picked)
    payroll.save(update_fields=[
        'total_gross', 'total_deduction', 'total_net', 'line_count', 'updated_at'])
    return payroll


def _ensure_payroll_type(cache, code, name, type, taxable=True):
    """薪资联动项（加班费/缺勤扣款/个税）缺失时自动建档。"""
    payroll_type = cache.get(code)
    if payroll_type is not None:
        return payroll_type
    payroll_type = PayrollType.objects.filter(code=code).first()
    if payroll_type is None:
        payroll_type = PayrollType.objects.create(
            code=code, name=name, type=type, taxable=taxable,
            sort_order=90 if type == PayrollType.Type.EARNING else 95,
        )
    cache[code] = payroll_type
    return payroll_type


def models_Q_end(end):
    from django.db.models import Q

    return Q(end_date__isnull=True) | Q(end_date__gte=end)


@transaction.atomic
def complete_payroll(payroll, operator=None):
    """完成薪资单：approval_doc_type 命中策略时由引擎转审批中，回调后再生成应付并过账。"""
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(payroll, DocAction.COMPLETE, operator=operator)


@transaction.atomic
def reverse_payroll_document(payroll, operator=None):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(payroll, DocAction.REVERSE, operator=operator)


@transaction.atomic
def void_payroll(payroll, operator=None):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(payroll, DocAction.VOID, operator=operator)


def delete_payroll(payroll):
    if payroll.doc_status != 'DR':
        raise ValueError('仅草稿薪资单可以删除')
    payroll.delete()


def _employee_partner(employee):
    from finance.services import ensure_employee_partner

    return ensure_employee_partner(employee)


@transaction.atomic
def apply_payroll(payroll, operator=None):
    """完成薪资单：逐员工生成应付（实发工资）。"""
    payroll = Payroll.objects.select_for_update().get(pk=payroll.pk)
    if not payroll.lines.exists():
        raise ValueError('薪资单没有明细')
    due = (payroll.doc_date or timezone.localdate())
    for line in payroll.lines.select_related('employee'):
        if line.payable_id or line.net_pay <= 0:
            continue
        partner = _employee_partner(line.employee)
        from finance.models import Payable

        payable = Payable.objects.create(
            code=next_number('payable'), partner=partner,
            amount=line.net_pay,
            due_date=due + timedelta(days=int(partner.credit_days or 0)),
            note=f'薪资 {payroll.code} {payroll.period}（{line.employee.username}）',
        )
        line.payable = payable
        line.save(update_fields=['payable'])
    payroll.completed_at = timezone.now()
    payroll.save(update_fields=['completed_at', 'updated_at'])
    return payroll


@transaction.atomic
def release_payroll_payables(payroll):
    """作废/冲销：未付款的员工应付随之删除。"""
    for line in payroll.lines.select_related('payable'):
        if line.payable_id:
            if line.payable.paid_amount > 0:
                raise ValueError('薪资应付已发生付款，不能冲销')
            payable = line.payable
            line.payable = None
            line.save(update_fields=['payable'])
            payable.delete()
    payroll.completed_at = None
    payroll.save(update_fields=['completed_at', 'updated_at'])


@transaction.atomic
def reverse_payroll(payroll, operator=None):
    release_payroll_payables(payroll)
    from .posting import reverse_payroll_fact

    reverse_payroll_fact(payroll)
    return payroll
