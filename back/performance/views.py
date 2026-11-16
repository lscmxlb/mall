"""绩效与 SLA API（M4-9）。"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import (
    Achievement,
    Benchmark,
    Goal,
    Measure,
    PerfReport,
    Ratio,
    SLACriteria,
    SLAGoal,
    SLAMeasure,
)
from .serializers import (
    AchievementSerializer,
    BenchmarkSerializer,
    BenchmarkWriteSerializer,
    GoalSerializer,
    GoalWriteSerializer,
    MeasureSerializer,
    MeasureWriteSerializer,
    PerfReportListSerializer,
    PerfReportSerializer,
    PerfReportWriteSerializer,
    RatioSerializer,
    RatioWriteSerializer,
    SLACriteriaSerializer,
    SLACriteriaWriteSerializer,
    SLAGoalSerializer,
    SLAGoalWriteSerializer,
    SLAMeasureSerializer,
)


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _obj(model, pk):
    return model.objects.filter(pk=pk).first() if pk else None


# ---------------------------------------------------------------------------
# 指标
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:measure:view')
def measure_list(request):
    qs = Measure.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), MeasureSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:measure:manage')
def measure_create(request):
    serializer = MeasureWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        measure = services.create_measure(
            code=data.get('code', ''), name=data.get('name', ''),
            calc_type=data.get('calc_type', Measure.CalcType.MANUAL),
            unit=data.get('unit', ''), description=data.get('description', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(MeasureSerializer(measure).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:measure:view')
def measure_detail(request, pk):
    measure = _obj(Measure, pk)
    if measure is None:
        return Response({'error': '指标不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(MeasureSerializer(measure).data)
    if not _has(request, 'perf:measure:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        measure.is_active = False
        measure.save(update_fields=['is_active', 'updated_at'])
        return Response({'ok': True})
    serializer = MeasureWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    for field, value in serializer.validated_data.items():
        if field != 'code':
            setattr(measure, field, value)
    measure.save()
    return Response(MeasureSerializer(measure).data)


# ---------------------------------------------------------------------------
# 目标 / 比率 / 基准
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:goal:view')
def goal_list(request):
    qs = Goal.objects.select_related('measure')
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), GoalSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:goal:manage')
def goal_create(request):
    serializer = GoalWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    measure = _obj(Measure, data.get('measure_id'))
    if measure is None:
        return Response({'error': '指标不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        goal = services.create_goal(
            code=data.get('code', ''), name=data.get('name', ''), measure=measure,
            target_value=data.get('target_value', 0),
            direction=data.get('direction', Goal.Direction.UP),
            weight=data.get('weight', 1),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(GoalSerializer(goal).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:goal:view')
def goal_detail(request, pk):
    goal = Goal.objects.filter(pk=pk).select_related('measure').first()
    if goal is None:
        return Response({'error': '目标不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(GoalSerializer(goal).data)
    if not _has(request, 'perf:goal:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        goal.is_active = False
        goal.save(update_fields=['is_active', 'updated_at'])
        return Response({'ok': True})
    serializer = GoalWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'measure_id' in data:
        data['measure'] = _obj(Measure, data.pop('measure_id'))
    for field, value in data.items():
        if field != 'code':
            setattr(goal, field, value)
    goal.save()
    return Response(GoalSerializer(goal).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:ratio:view')
def ratio_list(request):
    qs = Ratio.objects.select_related('numerator', 'denominator')
    return _paginate(request, qs.order_by('code'), RatioSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:ratio:manage')
def ratio_create(request):
    serializer = RatioWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    numerator = _obj(Measure, data.get('numerator_id'))
    denominator = _obj(Measure, data.get('denominator_id'))
    if numerator is None or denominator is None:
        return Response({'error': '分子/分母指标不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        ratio = services.create_ratio(
            code=data.get('code', ''), name=data.get('name', ''),
            numerator=numerator, denominator=denominator,
            multiplier=data.get('multiplier', 1),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(RatioSerializer(ratio).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:ratio:view')
def ratio_detail(request, pk):
    ratio = Ratio.objects.filter(pk=pk).first()
    if ratio is None:
        return Response({'error': '比率不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(RatioSerializer(ratio).data)
    if not _has(request, 'perf:ratio:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    ratio.is_active = False
    ratio.save(update_fields=['is_active'])
    return Response({'ok': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:benchmark:view')
def benchmark_list(request):
    qs = Benchmark.objects.select_related('measure')
    return _paginate(request, qs.order_by('code'), BenchmarkSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:benchmark:manage')
def benchmark_create(request):
    serializer = BenchmarkWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    measure = _obj(Measure, data.get('measure_id'))
    if measure is None:
        return Response({'error': '指标不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        row = services.create_benchmark(
            code=data.get('code', ''), name=data.get('name', ''), measure=measure,
            target_value=data.get('target_value', 0), note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(BenchmarkSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:benchmark:view')
def benchmark_detail(request, pk):
    row = Benchmark.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': '基准不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(BenchmarkSerializer(row).data)
    if not _has(request, 'perf:benchmark:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    row.delete()
    return Response({'ok': True})


# ---------------------------------------------------------------------------
# 达成 / 报表
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:view')
def achievement_list(request):
    if request.method == 'POST':
        if not _has(request, 'perf:report:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        if request.data.get('measure_id'):
            measure = _obj(Measure, request.data.get('measure_id'))
            if measure is None:
                return Response({'error': '指标不存在'}, status=status.HTTP_404_NOT_FOUND)
            try:
                row = services.set_manual_achievement(
                    measure, request.data.get('period'), request.data.get('value'))
            except ValueError as exc:
                return _action_error(exc)
            return Response(
                AchievementSerializer(row).data, status=status.HTTP_201_CREATED)
        try:
            count = services.compute_achievements(request.data.get('period'))
        except ValueError as exc:
            return _action_error(exc)
        return Response({'computed': count})
    qs = Achievement.objects.select_related('measure')
    if request.GET.get('period'):
        qs = qs.filter(period=request.GET['period'])
    return _paginate(request, qs.order_by('measure__code'), AchievementSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:view')
def report_list(request):
    qs = PerfReport.objects.all()
    if request.GET.get('period'):
        qs = qs.filter(period=request.GET['period'])
    return _paginate(request, qs.order_by('-period', '-id'), PerfReportListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:manage')
def report_create(request):
    serializer = PerfReportWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        report = services.create_report(
            data['period'], name=data.get('name', ''), operator=request.user,
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(PerfReportSerializer(report).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:view')
def report_detail(request, pk):
    report = PerfReport.objects.filter(pk=pk).first()
    if report is None:
        return Response({'error': '报表不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(PerfReportSerializer(report).data)
    if not _has(request, 'perf:report:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    try:
        services.delete_report(report)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:manage')
def report_complete(request, pk):
    report = PerfReport.objects.filter(pk=pk).first()
    if report is None:
        return Response({'error': '报表不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        report = services.complete_report(report, operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(PerfReportSerializer(report).data)


# ---------------------------------------------------------------------------
# SLA
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:view')
def criteria_list(request):
    qs = SLACriteria.objects.all()
    return _paginate(request, qs.order_by('code'), SLACriteriaSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:manage')
def criteria_create(request):
    serializer = SLACriteriaWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        row = services.create_sla_criteria(
            code=data.get('code', ''), name=data.get('name', ''),
            response_hours=data.get('response_hours', 4),
            resolve_hours=data.get('resolve_hours', 48),
            target_percent=data.get('target_percent', 95),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(SLACriteriaSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:view')
def criteria_detail(request, pk):
    row = SLACriteria.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': 'SLA 标准不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(SLACriteriaSerializer(row).data)
    if not _has(request, 'perf:sla:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        row.is_active = False
        row.save(update_fields=['is_active'])
        return Response({'ok': True})
    serializer = SLACriteriaWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    for field, value in serializer.validated_data.items():
        if field != 'code':
            setattr(row, field, value)
    row.save()
    return Response(SLACriteriaSerializer(row).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:view')
def sla_goal_list(request):
    qs = SLAGoal.objects.select_related('criteria', 'request_type')
    return _paginate(request, qs.order_by('code'), SLAGoalSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:manage')
def sla_goal_create(request):
    serializer = SLAGoalWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    criteria = _obj(SLACriteria, data.get('criteria_id'))
    if criteria is None:
        return Response({'error': 'SLA 标准不存在'}, status=status.HTTP_404_NOT_FOUND)
    request_type = None
    if data.get('request_type_id'):
        from request.models import RequestType

        request_type = RequestType.objects.filter(pk=data['request_type_id']).first()
    try:
        row = services.create_sla_goal(
            code=data.get('code', ''), name=data.get('name', ''), criteria=criteria,
            request_type=request_type,
            target_percent=data.get('target_percent', criteria.target_percent),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(SLAGoalSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:view')
def sla_goal_detail(request, pk):
    row = SLAGoal.objects.filter(pk=pk).first()
    if row is None:
        return Response({'error': 'SLA 目标不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(SLAGoalSerializer(row).data)
    if not _has(request, 'perf:sla:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    row.is_active = False
    row.save(update_fields=['is_active'])
    return Response({'ok': True})


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:sla:view')
def sla_measure_list(request):
    if request.method == 'POST':
        if not _has(request, 'perf:sla:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            count = services.calc_sla_measures(request.data.get('period'))
        except ValueError as exc:
            return _action_error(exc)
        return Response({'computed': count})
    qs = SLAMeasure.objects.select_related('goal')
    if request.GET.get('period'):
        qs = qs.filter(period=request.GET['period'])
    return _paginate(request, qs.order_by('-period', 'goal__code'), SLAMeasureSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('perf:report:view')
def perf_stats(request):
    try:
        data = services.performance_stats(request.GET.get('period'))
    except ValueError as exc:
        return _action_error(exc)
    return Response(data)
