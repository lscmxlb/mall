"""绩效服务（M4-9）：指标计算 / 目标报表 / SLA 度量。"""
import calendar
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.services import next_number

from .models import (
    Achievement,
    Benchmark,
    Goal,
    Measure,
    PerfReport,
    PerfReportLine,
    Ratio,
    SLACriteria,
    SLAGoal,
    SLAMeasure,
)

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def period_range(period):
    try:
        parsed = datetime.strptime((period or '').strip(), '%Y%m')
    except ValueError:
        raise ValueError('期间格式应为 YYYYMM')
    last = calendar.monthrange(parsed.year, parsed.month)[1]
    return date(parsed.year, parsed.month, 1), date(parsed.year, parsed.month, last)


# ---------------------------------------------------------------------------
# 主数据
# ---------------------------------------------------------------------------

def create_measure(*, code, name, calc_type=Measure.CalcType.MANUAL, unit='',
                   description=''):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('指标编码与名称不能为空')
    if calc_type not in Measure.CalcType.values:
        raise ValueError('计算方式不合法')
    return Measure.objects.update_or_create(
        code=code,
        defaults={
            'name': name.strip()[:100], 'calc_type': calc_type,
            'unit': (unit or '')[:20], 'description': (description or '')[:300],
            'is_active': True,
        },
    )[0]


def create_goal(*, code, name, measure, target_value=0, direction=Goal.Direction.UP,
                weight=1):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip() or measure is None:
        raise ValueError('目标编码/名称/指标不能为空')
    if direction not in Goal.Direction.values:
        raise ValueError('目标方向不合法')
    if Decimal(weight or 0) <= 0:
        raise ValueError('权重必须大于 0')
    return Goal.objects.update_or_create(
        code=code,
        defaults={
            'name': name.strip()[:100], 'measure': measure,
            'target_value': Decimal(target_value or 0), 'direction': direction,
            'weight': Decimal(weight or 1), 'is_active': True,
        },
    )[0]


def create_ratio(*, code, name, numerator, denominator, multiplier=1):
    if numerator is None or denominator is None:
        raise ValueError('分子/分母指标不能为空')
    if numerator.pk == denominator.pk:
        raise ValueError('分子与分母不能相同')
    return Ratio.objects.update_or_create(
        code=(code or '').strip().upper(),
        defaults={
            'name': (name or '').strip()[:100], 'numerator': numerator,
            'denominator': denominator, 'multiplier': Decimal(multiplier or 1),
            'is_active': True,
        },
    )[0]


def create_benchmark(*, code, name, measure, target_value=0, note=''):
    if measure is None:
        raise ValueError('基准指标不能为空')
    return Benchmark.objects.update_or_create(
        code=(code or '').strip().upper(),
        defaults={
            'name': (name or '').strip()[:100], 'measure': measure,
            'target_value': Decimal(target_value or 0), 'note': (note or '')[:300],
        },
    )[0]


def create_sla_criteria(*, code, name, response_hours=4, resolve_hours=48,
                        target_percent=95):
    if Decimal(target_percent or 0) <= 0:
        raise ValueError('目标达成率必须大于 0')
    return SLACriteria.objects.update_or_create(
        code=(code or '').strip().upper(),
        defaults={
            'name': (name or '').strip()[:100], 'response_hours': int(response_hours),
            'resolve_hours': int(resolve_hours),
            'target_percent': Decimal(target_percent or 0), 'is_active': True,
        },
    )[0]


def create_sla_goal(*, code, name, criteria, request_type=None, target_percent=95):
    if criteria is None:
        raise ValueError('SLA 标准不能为空')
    return SLAGoal.objects.update_or_create(
        code=(code or '').strip().upper(),
        defaults={
            'name': (name or '').strip()[:100], 'criteria': criteria,
            'request_type': request_type,
            'target_percent': Decimal(target_percent or 0), 'is_active': True,
        },
    )[0]


# ---------------------------------------------------------------------------
# 指标计算
# ---------------------------------------------------------------------------

def compute_measure(measure, period):
    start, end = period_range(period)
    if measure.calc_type == Measure.CalcType.REQUEST_RESOLVED:
        from request.models import Request

        return Decimal(Request.objects.filter(
            resolved_at__date__gte=start, resolved_at__date__lte=end,
        ).count())
    if measure.calc_type == Measure.CalcType.REQUEST_SLA:
        from request.models import Request

        tickets = Request.objects.select_related('request_type').filter(
            resolved_at__date__gte=start, resolved_at__date__lte=end)
        total = 0
        within = 0
        for ticket in tickets:
            total += 1
            hours = ticket.request_type.resolve_hours if ticket.request_type_id else 48
            if ticket.resolved_at and ticket.resolved_at - ticket.created_at <= timedelta(
                    hours=hours):
                within += 1
        if total == 0:
            return Decimal('0.00')
        return (Decimal(within) / Decimal(total) * 100).quantize(
            MONEY, rounding=ROUND_HALF_UP)
    if measure.calc_type == Measure.CalcType.PAYROLL_NET:
        from hr.models import Payroll

        total = Payroll.objects.filter(
            period=period, doc_status='CO').aggregate(total=Sum('total_net'))['total']
        return Decimal(total or 0).quantize(MONEY)
    if measure.calc_type == Measure.CalcType.SALES_INVOICE_AMOUNT:
        from accounting.models import Invoice

        qs = Invoice.objects.filter(
            direction=Invoice.Direction.SALES, doc_status='CO',
            doc_date__gte=start, doc_date__lte=end).prefetch_related('lines')
        total = sum((invoice.total_amount for invoice in qs), Decimal('0'))
        return Decimal(total).quantize(MONEY)
    achievement = Achievement.objects.filter(measure=measure, period=period).first()
    return achievement.value if achievement else Decimal('0')


@transaction.atomic
def compute_achievements(period):
    period_range(period)
    count = 0
    for measure in Measure.objects.filter(is_active=True).exclude(
            calc_type=Measure.CalcType.MANUAL):
        value = compute_measure(measure, period)
        Achievement.objects.update_or_create(
            measure=measure, period=period, defaults={'value': value})
        count += 1
    return count


@transaction.atomic
def set_manual_achievement(measure, period, value):
    if measure.calc_type != Measure.CalcType.MANUAL:
        raise ValueError('仅手工指标可以录入实际值')
    period_range(period)
    achievement, _ = Achievement.objects.update_or_create(
        measure=measure, period=period, defaults={'value': Decimal(value or 0)})
    return achievement


def _score(goal, actual):
    target = Decimal(goal.target_value or 0)
    actual = Decimal(actual or 0)
    if target <= 0:
        return Decimal('100.00') if actual >= 0 else Decimal('0.00')
    if goal.direction == Goal.Direction.DOWN:
        if actual <= 0:
            return Decimal('100.00')
        score = target / actual * 100
    else:
        score = actual / target * 100
    return min(score, Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


@transaction.atomic
def create_report(period, *, name='', operator=None, note=''):
    period_range(period)
    report = PerfReport.objects.create(
        code=next_number('perf_report'), name=(name or f'{period} 绩效报表')[:100],
        period=period, created_by=operator, note=(note or '')[:300],
    )
    total_weight = Decimal('0')
    weighted = Decimal('0')
    for goal in Goal.objects.filter(is_active=True).select_related('measure'):
        achievement = Achievement.objects.filter(
            measure=goal.measure, period=period).first()
        actual = achievement.value if achievement else Decimal('0')
        score = _score(goal, actual)
        weight = Decimal(goal.weight or 1)
        PerfReportLine.objects.create(
            report=report, goal=goal, target_value=goal.target_value,
            actual_value=actual, score=score, weight=weight,
        )
        total_weight += weight
        weighted += score * weight
    report.total_score = (
        weighted / total_weight).quantize(Decimal('0.01')) if total_weight else Decimal('0')
    report.save(update_fields=['total_score', 'updated_at'])
    return report


@transaction.atomic
def complete_report(report, operator=None):
    report = PerfReport.objects.select_for_update().get(pk=report.pk)
    if report.status == PerfReport.Status.COMPLETED:
        raise ValueError('绩效报表已完成')
    if not report.lines.exists():
        raise ValueError('绩效报表没有明细')
    report.status = PerfReport.Status.COMPLETED
    report.completed_at = timezone.now()
    report.save(update_fields=['status', 'completed_at', 'updated_at'])
    return report


def delete_report(report):
    if report.status != PerfReport.Status.DRAFT:
        raise ValueError('仅草稿报表可以删除')
    report.delete()


# ---------------------------------------------------------------------------
# SLA 度量
# ---------------------------------------------------------------------------

@transaction.atomic
def calc_sla_measures(period):
    from request.models import Request

    start, end = period_range(period)
    count = 0
    for goal in SLAGoal.objects.filter(is_active=True).select_related('criteria'):
        qs = Request.objects.filter(
            resolved_at__date__gte=start, resolved_at__date__lte=end)
        if goal.request_type_id:
            qs = qs.filter(request_type_id=goal.request_type_id)
        total = 0
        within = 0
        hours = goal.criteria.resolve_hours
        for ticket in qs:
            total += 1
            if ticket.resolved_at and ticket.created_at and (
                    ticket.resolved_at - ticket.created_at <= timedelta(hours=hours)):
                within += 1
        rate = (Decimal(within) / Decimal(total) * 100).quantize(
            MONEY, rounding=ROUND_HALF_UP) if total else Decimal('0.00')
        SLAMeasure.objects.update_or_create(
            goal=goal, period=period,
            defaults={
                'total_count': total, 'within_count': within,
                'compliance_rate': rate,
                'achieved': rate >= Decimal(goal.target_percent or 0),
            },
        )
        count += 1
    return count


def performance_stats(period=None):
    period = period or timezone.localdate().strftime('%Y%m')
    achievements = [
        {'measure': row.measure.code, 'name': row.measure.name, 'value': str(row.value),
         'unit': row.measure.unit}
        for row in Achievement.objects.filter(period=period).select_related('measure')
    ]
    sla = [
        {'goal': row.goal.code, 'name': row.goal.name,
         'compliance_rate': str(row.compliance_rate), 'achieved': row.achieved,
         'total_count': row.total_count}
        for row in SLAMeasure.objects.filter(period=period).select_related('goal')
    ]
    return {
        'period': period, 'achievements': achievements, 'sla': sla,
        'reports': PerfReport.objects.filter(period=period).count(),
    }
