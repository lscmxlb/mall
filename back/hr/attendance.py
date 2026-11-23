"""考勤服务：班次排班、打卡判定、请假/加班审批、月度汇总与薪资联动。"""
import calendar
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    AttendanceMonthlySummary,
    AttendanceRecord,
    AttendanceRule,
    Holiday,
    LeaveRequest,
    OvertimeRequest,
    Shift,
    ShiftAssignment,
)

ZERO = Decimal('0.00')
UNSET = object()

WORKING_STATUSES = (
    AttendanceRecord.Status.NORMAL,
    AttendanceRecord.Status.LATE,
    AttendanceRecord.Status.EARLY,
    AttendanceRecord.Status.LATE_EARLY,
)


def _money(value):
    from decimal import ROUND_HALF_UP

    return Decimal(value or 0).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def parse_period(period):
    text = (period or '').strip()
    if not re.fullmatch(r'\d{6}', text):
        raise ValueError('期间格式应为 YYYYMM')
    year, month = int(text[:4]), int(text[4:])
    if not 1 <= month <= 12:
        raise ValueError('期间月份不合法')
    return year, month, text


def period_bounds(period):
    year, month, text = parse_period(period)
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last), text


def get_rule():
    """取启用的考勤规则；缺省时自动建一条默认规则。"""
    rule = AttendanceRule.objects.filter(is_active=True).order_by('id').first()
    if rule is None:
        rule = AttendanceRule.objects.create(
            code='DEFAULT', name='默认考勤规则',
        )
    return rule


def shift_bounds(day, shift):
    """返回班次在指定日期的起止时间（跨天自动顺延）。"""
    start = timezone.make_aware(datetime.combine(day, shift.start_time))
    end_day = day + timedelta(days=1) if shift.is_cross_day else day
    end = timezone.make_aware(datetime.combine(end_day, shift.end_time))
    return start, end


def _approval_guard(doc, status, action):
    if doc.status in (LeaveRequest.Status.CANCELLED, LeaveRequest.Status.REJECTED) \
            and action in ('approve', 'reject'):
        raise ValueError('已结束的申请不能再次审批')
    if doc.status == getattr(doc.__class__.Status, 'APPROVED', 'approved') \
            and action in ('approve', 'reject'):
        raise ValueError('已批准的申请不能再次审批')


# ---------------------------------------------------------------------------
# 打卡判定
# ---------------------------------------------------------------------------

def analyze_record(record, *, save=True):
    """按班次/节假日/请假判定打卡状态与时长。"""
    day = record.date
    assignment = ShiftAssignment.objects.filter(
        employee_id=record.employee_id, date=day,
    ).select_related('shift').first()
    if record.shift_id is None and assignment is not None:
        record.shift = assignment.shift
    shift = record.shift

    leave_exists = LeaveRequest.objects.filter(
        employee_id=record.employee_id,
        status=LeaveRequest.Status.APPROVED,
        start_at__date__lte=day,
        end_at__date__gte=day,
    ).exists()
    holiday = Holiday.objects.filter(date=day).first()

    record.late_minutes = 0
    record.early_minutes = 0
    record.work_minutes = 0
    record.overtime_minutes = 0

    if leave_exists:
        record.status = AttendanceRecord.Status.LEAVE
    elif holiday is not None and holiday.kind == Holiday.Kind.HOLIDAY:
        record.status = AttendanceRecord.Status.REST
    elif shift is None:
        record.status = AttendanceRecord.Status.REST
    elif record.check_in is None and record.check_out is None:
        record.status = AttendanceRecord.Status.ABSENT
    elif record.check_in is None or record.check_out is None:
        record.status = AttendanceRecord.Status.MISSING
    else:
        start, end = shift_bounds(day, shift)
        late = max(0, int((record.check_in - start).total_seconds() // 60))
        early = max(0, int((end - record.check_out).total_seconds() // 60))
        late = late if late > shift.late_grace_minutes else 0
        early = early if early > shift.early_grace_minutes else 0
        record.late_minutes = late
        record.early_minutes = early
        minutes = int((record.check_out - record.check_in).total_seconds() // 60)
        record.work_minutes = max(0, minutes - int(shift.break_minutes or 0))
        record.overtime_minutes = max(
            0, int((record.check_out - end).total_seconds() // 60),
        )
        if late and early:
            record.status = AttendanceRecord.Status.LATE_EARLY
        elif late:
            record.status = AttendanceRecord.Status.LATE
        elif early:
            record.status = AttendanceRecord.Status.EARLY
        else:
            record.status = AttendanceRecord.Status.NORMAL

    if save:
        record.save()
    return record


@transaction.atomic
def punch(employee, day, *, check_in=UNSET, check_out=UNSET, shift=UNSET,
          source=AttendanceRecord.Source.MANUAL, note=None):
    """登记/更新某员工某天的打卡并重新判定。"""
    record = AttendanceRecord.objects.filter(employee=employee, date=day).first()
    if record is None:
        record = AttendanceRecord(employee=employee, date=day)
    if check_in is not UNSET:
        record.check_in = check_in
    if check_out is not UNSET:
        record.check_out = check_out
    if shift is not UNSET:
        record.shift = shift
    if source:
        record.source = source
    if note is not None:
        record.note = (note or '')[:300]
    return analyze_record(record)


@transaction.atomic
def generate_records(start, end, employee_ids=None):
    """按排班生成打卡记录（无打卡则判定缺勤），已存在的重新判定。"""
    qs = ShiftAssignment.objects.filter(
        date__gte=start, date__lte=end, shift__isnull=False,
    ).select_related('shift')
    if employee_ids:
        qs = qs.filter(employee_id__in=list(employee_ids))
    created = 0
    for assignment in qs:
        record = AttendanceRecord.objects.filter(
            employee_id=assignment.employee_id, date=assignment.date,
        ).first()
        if record is None:
            record = AttendanceRecord.objects.create(
                employee_id=assignment.employee_id,
                date=assignment.date,
                shift=assignment.shift,
            )
            created += 1
        else:
            record.shift = assignment.shift
        analyze_record(record)
    return {'created': created, 'checked': qs.count()}


# ---------------------------------------------------------------------------
# 请假 / 加班
# ---------------------------------------------------------------------------

@transaction.atomic
def create_leave(employee, *, leave_type, start_at, end_at, days=None, reason=''):
    if start_at is None or end_at is None:
        raise ValueError('请假起止时间不能为空')
    if end_at <= start_at:
        raise ValueError('请假结束时间必须晚于开始时间')
    if leave_type not in LeaveRequest.LeaveType.values:
        raise ValueError('请假类型不合法')
    if days is None:
        days = Decimal(max(1, (end_at.date() - start_at.date()).days + 1))
    days = Decimal(str(days))
    if days <= 0:
        raise ValueError('请假天数必须大于 0')
    return LeaveRequest.objects.create(
        employee=employee, leave_type=leave_type, start_at=start_at, end_at=end_at,
        days=days, reason=(reason or '')[:300],
    )


@transaction.atomic
def approve_leave(leave, operator=None):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave.pk)
    _approval_guard(leave, leave.status, 'approve')
    if leave.status != LeaveRequest.Status.DRAFT:
        raise ValueError('仅草稿状态可以批准')
    leave.status = LeaveRequest.Status.APPROVED
    leave.approved_by = operator
    leave.approved_at = timezone.now()
    leave.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    _mark_leave_records(leave)
    return leave


@transaction.atomic
def reject_leave(leave, operator=None):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave.pk)
    if leave.status != LeaveRequest.Status.DRAFT:
        raise ValueError('仅草稿状态可以驳回')
    leave.status = LeaveRequest.Status.REJECTED
    leave.approved_by = operator
    leave.approved_at = timezone.now()
    leave.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    return leave


@transaction.atomic
def cancel_leave(leave):
    leave = LeaveRequest.objects.select_for_update().get(pk=leave.pk)
    if leave.status not in (LeaveRequest.Status.DRAFT, LeaveRequest.Status.APPROVED):
        raise ValueError('已驳回/已取消的申请不能取消')
    leave.status = LeaveRequest.Status.CANCELLED
    leave.save(update_fields=['status', 'updated_at'])
    return leave


def _mark_leave_records(leave):
    day = leave.start_at.date()
    last = leave.end_at.date()
    while day <= last:
        record = AttendanceRecord.objects.filter(
            employee_id=leave.employee_id, date=day,
        ).first()
        if record is not None:
            analyze_record(record)
        day += timedelta(days=1)


def create_overtime(employee, *, day, start_time, end_time, kind, reason='', hours=None):
    if day is None or start_time is None or end_time is None:
        raise ValueError('加班日期与起止时间不能为空')
    if kind not in OvertimeRequest.Kind.values:
        raise ValueError('加班类型不合法')
    start = timezone.make_aware(datetime.combine(day, start_time))
    end_day = day + timedelta(days=1) if end_time <= start_time else day
    end = timezone.make_aware(datetime.combine(end_day, end_time))
    if hours is None:
        hours = Decimal(str(round((end - start).total_seconds() / 3600, 1)))
    hours = Decimal(str(hours))
    if hours <= 0:
        raise ValueError('加班小时必须大于 0')
    return OvertimeRequest.objects.create(
        employee=employee, date=day, start_time=start_time, end_time=end_time,
        hours=hours, kind=kind, reason=(reason or '')[:300],
    )


@transaction.atomic
def approve_overtime(overtime, operator=None):
    overtime = OvertimeRequest.objects.select_for_update().get(pk=overtime.pk)
    if overtime.status != OvertimeRequest.Status.DRAFT:
        raise ValueError('仅草稿状态可以批准')
    overtime.status = OvertimeRequest.Status.APPROVED
    overtime.approved_by = operator
    overtime.approved_at = timezone.now()
    overtime.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    return overtime


@transaction.atomic
def reject_overtime(overtime, operator=None):
    overtime = OvertimeRequest.objects.select_for_update().get(pk=overtime.pk)
    if overtime.status != OvertimeRequest.Status.DRAFT:
        raise ValueError('仅草稿状态可以驳回')
    overtime.status = OvertimeRequest.Status.REJECTED
    overtime.approved_by = operator
    overtime.approved_at = timezone.now()
    overtime.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    return overtime


@transaction.atomic
def cancel_overtime(overtime):
    overtime = OvertimeRequest.objects.select_for_update().get(pk=overtime.pk)
    if overtime.status not in (OvertimeRequest.Status.DRAFT, OvertimeRequest.Status.APPROVED):
        raise ValueError('已驳回/已取消的申请不能取消')
    overtime.status = OvertimeRequest.Status.CANCELLED
    overtime.save(update_fields=['status', 'updated_at'])
    return overtime


# ---------------------------------------------------------------------------
# 月度汇总
# ---------------------------------------------------------------------------

def _overlap_days(leave, start, end):
    first = max(leave.start_at.date(), start)
    last = min(leave.end_at.date(), end)
    if last < first:
        return 0
    return (last - first).days + 1


@transaction.atomic
def generate_monthly_summary(period, employee_ids=None):
    """汇总某月考勤：应出勤/实际/迟到早退/缺勤/请假/加班小时。"""
    start, end, text = period_bounds(period)
    assignments = ShiftAssignment.objects.filter(
        date__gte=start, date__lte=end, shift__isnull=False,
    ).select_related('shift')
    if employee_ids:
        assignments = assignments.filter(employee_id__in=list(employee_ids))
    holiday_dates = set(
        Holiday.objects.filter(
            date__gte=start, date__lte=end, kind=Holiday.Kind.HOLIDAY,
        ).values_list('date', flat=True)
    )

    scheduled = {}
    for assignment in assignments:
        if assignment.date in holiday_dates:
            continue
        scheduled.setdefault(assignment.employee_id, 0)
        scheduled[assignment.employee_id] += 1

    records_qs = AttendanceRecord.objects.filter(date__gte=start, date__lte=end)
    if employee_ids:
        records_qs = records_qs.filter(employee_id__in=list(employee_ids))
    records = {}
    for record in records_qs:
        records.setdefault(record.employee_id, []).append(record)

    leaves_qs = LeaveRequest.objects.filter(
        status=LeaveRequest.Status.APPROVED,
        start_at__date__lte=end, end_at__date__gte=start,
    )
    if employee_ids:
        leaves_qs = leaves_qs.filter(employee_id__in=list(employee_ids))
    leave_days = {}
    for leave in leaves_qs:
        leave_days.setdefault(leave.employee_id, Decimal('0'))
        leave_days[leave.employee_id] += Decimal(_overlap_days(leave, start, end))

    overtime_qs = OvertimeRequest.objects.filter(
        status=OvertimeRequest.Status.APPROVED, date__gte=start, date__lte=end,
    )
    if employee_ids:
        overtime_qs = overtime_qs.filter(employee_id__in=list(employee_ids))
    overtime = {}
    for row in overtime_qs:
        bucket = overtime.setdefault(row.employee_id, {
            OvertimeRequest.Kind.WEEKDAY: ZERO,
            OvertimeRequest.Kind.WEEKEND: ZERO,
            OvertimeRequest.Kind.HOLIDAY: ZERO,
        })
        bucket[row.kind] += Decimal(row.hours or 0)

    employee_set = set(scheduled) | set(records) | set(leave_days) | set(overtime)
    results = []
    for employee_id in sorted(employee_set):
        rows = records.get(employee_id, [])
        counts = {status: 0 for status in AttendanceRecord.Status.values}
        for record in rows:
            counts[record.status] = counts.get(record.status, 0) + 1
        bucket = overtime.get(employee_id, {})
        summary, _ = AttendanceMonthlySummary.objects.update_or_create(
            employee_id=employee_id, period=text,
            defaults={
                'work_days': Decimal(scheduled.get(employee_id, 0)),
                'actual_days': Decimal(
                    sum(counts.get(status, 0) for status in WORKING_STATUSES)),
                'late_count': counts.get(AttendanceRecord.Status.LATE, 0)
                + counts.get(AttendanceRecord.Status.LATE_EARLY, 0),
                'late_minutes': sum(r.late_minutes for r in rows),
                'early_count': counts.get(AttendanceRecord.Status.EARLY, 0)
                + counts.get(AttendanceRecord.Status.LATE_EARLY, 0),
                'early_minutes': sum(r.early_minutes for r in rows),
                'absent_days': Decimal(counts.get(AttendanceRecord.Status.ABSENT, 0)),
                'leave_days': leave_days.get(employee_id, ZERO),
                'missing_count': counts.get(AttendanceRecord.Status.MISSING, 0),
                'overtime_hours': (
                    bucket.get(OvertimeRequest.Kind.WEEKDAY, ZERO)
                    + bucket.get(OvertimeRequest.Kind.WEEKEND, ZERO)
                    + bucket.get(OvertimeRequest.Kind.HOLIDAY, ZERO)
                ),
                'weekday_overtime_hours': bucket.get(OvertimeRequest.Kind.WEEKDAY, ZERO),
                'weekend_overtime_hours': bucket.get(OvertimeRequest.Kind.WEEKEND, ZERO),
                'holiday_overtime_hours': bucket.get(OvertimeRequest.Kind.HOLIDAY, ZERO),
            },
        )
        results.append(summary)
    return results


def ensure_summary(employee_id, period, rule=None):
    summary = AttendanceMonthlySummary.objects.filter(
        employee_id=employee_id, period=period,
    ).first()
    if summary is None:
        generate_monthly_summary(period, [employee_id])
        summary = AttendanceMonthlySummary.objects.filter(
            employee_id=employee_id, period=period,
        ).first()
    return summary


def hourly_rate(base_salary, rule):
    base = Decimal(base_salary or 0)
    denominator = Decimal(rule.standard_days or 0) * Decimal(rule.daily_hours or 0)
    if base <= 0 or denominator <= 0:
        return ZERO
    return base / denominator


def overtime_pay(summary, base_salary, rule=None):
    rule = rule or get_rule()
    rate = hourly_rate(base_salary, rule)
    amount = (
        Decimal(summary.weekday_overtime_hours or 0) * Decimal(rule.weekday_multiplier or 0)
        + Decimal(summary.weekend_overtime_hours or 0) * Decimal(rule.weekend_multiplier or 0)
        + Decimal(summary.holiday_overtime_hours or 0) * Decimal(rule.holiday_multiplier or 0)
    ) * rate
    return _money(amount)


def absence_deduction(summary, base_salary, rule=None):
    rule = rule or get_rule()
    base = Decimal(base_salary or 0)
    days = Decimal(rule.standard_days or 0)
    if base <= 0 or days <= 0:
        return ZERO
    return _money(base / days * Decimal(summary.absent_days or 0))