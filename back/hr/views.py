"""HR API（M4-7 + 考勤/个税）：职类/职位/任职/薪资项/薪资单/班次/排班/打卡/请假/加班/汇总/个税。"""
from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.exceptions import DocActionError, InvalidActionError
from roles.permissions import require_any_permission, require_permission

from . import attendance as attendance_service
from . import services
from . import tax as tax_service
from .models import (
    AttendanceMonthlySummary,
    AttendanceRecord,
    AttendanceRule,
    EmployeeTaxProfile,
    Holiday,
    Job,
    JobAssignment,
    JobCategory,
    LeaveRequest,
    OvertimeRequest,
    Payroll,
    PayrollType,
    Shift,
    ShiftAssignment,
)
from .serializers import (
    AttendancePunchSerializer,
    AttendanceRecordSerializer,
    AttendanceRuleSerializer,
    AttendanceSummarySerializer,
    EmployeeSerializer,
    EmployeeTaxProfileSerializer,
    EmployeeTaxProfileWriteSerializer,
    HolidaySerializer,
    JobAssignmentSerializer,
    JobAssignmentWriteSerializer,
    JobCategorySerializer,
    JobCategoryWriteSerializer,
    JobSerializer,
    JobWriteSerializer,
    LeaveRequestSerializer,
    LeaveWriteSerializer,
    OvertimeRequestSerializer,
    OvertimeWriteSerializer,
    PayrollGenerateSerializer,
    PayrollListSerializer,
    PayrollSerializer,
    PayrollTypeSerializer,
    PayrollTypeWriteSerializer,
    ShiftAssignmentSerializer,
    ShiftAssignmentWriteSerializer,
    ShiftSerializer,
    ShiftWriteSerializer,
)

User = get_user_model()

# 考勤中心同一页面族（班次/排班/打卡/汇总）共用读接口：持有任一子菜单键即可读。
ATTENDANCE_READ_KEYS = (
    'hr:attendance:view',
    'hr:schedule:view',
    'hr:attendance_record:view',
    'hr:attendance_summary:view',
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


def _category(pk):
    return JobCategory.objects.filter(pk=pk).first() if pk else None


def _job(pk):
    return Job.objects.filter(pk=pk).first() if pk else None


def _assignment(pk):
    return JobAssignment.objects.select_related('employee', 'job').filter(pk=pk).first()


def _payroll_type(pk):
    return PayrollType.objects.filter(pk=pk).first() if pk else None


def _payroll(pk):
    return Payroll.objects.filter(pk=pk).first()


# ---------------------------------------------------------------------------
# 职类 / 职位
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:category:view')
def category_list(request):
    qs = JobCategory.objects.all()
    if request.GET.get('q'):
        q = request.GET['q']
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), JobCategorySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:category:manage')
def category_create(request):
    serializer = JobCategoryWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        category = services.create_job_category(
            code=data.get('code', ''), name=data.get('name', ''),
            description=data.get('description', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(JobCategorySerializer(category).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:category:view')
def category_detail(request, pk):
    category = _category(pk)
    if category is None:
        return Response({'error': '职类不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(JobCategorySerializer(category).data)
    if not _has(request, 'hr:category:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_job_category(category)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    serializer = JobCategoryWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        category = services.update_job_category(category, **serializer.validated_data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(JobCategorySerializer(category).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:job:view')
def job_list(request):
    qs = Job.objects.select_related('category')
    if request.GET.get('q'):
        q = request.GET['q']
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    if request.GET.get('category_id'):
        qs = qs.filter(category_id=request.GET['category_id'])
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), JobSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:job:manage')
def job_create(request):
    serializer = JobWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        job = services.create_job(
            code=data.get('code', ''), name=data.get('name', ''),
            category=_category(data.get('category_id')),
            description=data.get('description', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:job:view')
def job_detail(request, pk):
    job = _job(pk)
    if job is None:
        return Response({'error': '职位不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(JobSerializer(job).data)
    if not _has(request, 'hr:job:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_job(job)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    serializer = JobWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'category_id' in data:
        data['category'] = _category(data.pop('category_id'))
    try:
        job = services.update_job(job, **data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(JobSerializer(job).data)


# ---------------------------------------------------------------------------
# 任职
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:assignment:view')
def assignment_list(request):
    qs = JobAssignment.objects.select_related('employee', 'job')
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    if request.GET.get('job_id'):
        qs = qs.filter(job_id=request.GET['job_id'])
    if request.GET.get('active') in ('1', 'true'):
        from django.utils import timezone

        today = timezone.localdate()
        qs = qs.filter(Q(end_date__isnull=True) | Q(end_date__gte=today))
    return _paginate(request, qs.order_by('-start_date', '-id'), JobAssignmentSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:assignment:manage')
def assignment_create(request):
    serializer = JobAssignmentWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    employee = User.objects.filter(pk=data.get('employee_id')).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    job = _job(data.get('job_id'))
    if job is None:
        return Response({'error': '职位不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        assignment = services.create_assignment(
            employee=employee, job=job, start_date=data.get('start_date'),
            end_date=data.get('end_date'), is_primary=data.get('is_primary', True),
            salary=data.get('salary', 0), note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(
        JobAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:assignment:view')
def assignment_detail(request, pk):
    assignment = _assignment(pk)
    if assignment is None:
        return Response({'error': '任职记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(JobAssignmentSerializer(assignment).data)
    if not _has(request, 'hr:assignment:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.end_assignment(assignment)
        except ValueError as exc:
            return _action_error(exc)
        return Response(JobAssignmentSerializer(assignment).data)
    serializer = JobAssignmentWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    fields = dict(serializer.validated_data)
    if 'job_id' in fields:
        fields['job'] = _job(fields.pop('job_id'))
    if 'employee_id' in fields:
        fields['employee'] = User.objects.filter(pk=fields.pop('employee_id')).first()
    for field in ('employee', 'job', 'start_date', 'end_date', 'is_primary', 'salary', 'note'):
        if field in fields:
            setattr(assignment, field, fields[field])
    assignment.save()
    return Response(JobAssignmentSerializer(assignment).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:assignment:view')
def employee_list(request):
    qs = User.objects.filter(is_active=True)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) |
                       Q(last_name__icontains=q))
    return _paginate(request, qs.order_by('username'), EmployeeSerializer)


# ---------------------------------------------------------------------------
# 薪资项
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:type:view')
def type_list(request):
    qs = PayrollType.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('sort_order', 'code'), PayrollTypeSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:type:manage')
def type_create(request):
    serializer = PayrollTypeWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        payroll_type = services.create_payroll_type(
            code=data.get('code', ''), name=data.get('name', ''),
            type=data.get('type', PayrollType.Type.EARNING),
            default_amount=data.get('default_amount', 0),
            taxable=data.get('taxable', True), sort_order=data.get('sort_order', 0),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(PayrollTypeSerializer(payroll_type).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:type:view')
def type_detail(request, pk):
    payroll_type = _payroll_type(pk)
    if payroll_type is None:
        return Response({'error': '薪资项不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(PayrollTypeSerializer(payroll_type).data)
    if not _has(request, 'hr:type:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        payroll_type.is_active = False
        payroll_type.save(update_fields=['is_active', 'updated_at'])
        return Response({'ok': True})
    serializer = PayrollTypeWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        payroll_type = services.update_payroll_type(
            payroll_type, **serializer.validated_data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(PayrollTypeSerializer(payroll_type).data)


# ---------------------------------------------------------------------------
# 薪资单
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:view')
def payroll_list(request):
    qs = Payroll.objects.all()
    if request.GET.get('period'):
        qs = qs.filter(period=request.GET['period'])
    if request.GET.get('status'):
        qs = qs.filter(doc_status=request.GET['status'])
    return _paginate(request, qs.order_by('-period', '-id'), PayrollListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:create')
def payroll_generate(request):
    serializer = PayrollGenerateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        payroll = services.generate_payroll(
            data['period'], doc_date=data.get('doc_date'),
            include_defaults=data.get('include_defaults', True),
            extra_items=data.get('extra_items'), operator=request.user,
            note=data.get('note', ''),
            apply_attendance=data.get('apply_attendance', False),
            apply_iit=data.get('apply_iit', False),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(PayrollSerializer(payroll).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:view')
def payroll_detail(request, pk):
    payroll = _payroll(pk)
    if payroll is None:
        return Response({'error': '薪资单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PayrollSerializer(payroll).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:create')
def payroll_delete(request, pk):
    payroll = _payroll(pk)
    if payroll is None:
        return Response({'error': '薪资单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_payroll(payroll)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:complete')
def payroll_complete(request, pk):
    payroll = _payroll(pk)
    if payroll is None:
        return Response({'error': '薪资单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        payroll = services.complete_payroll(payroll, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(PayrollSerializer(payroll).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:payroll:complete')
def payroll_void(request, pk):
    payroll = _payroll(pk)
    if payroll is None:
        return Response({'error': '薪资单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        payroll = services.void_payroll(payroll, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(PayrollSerializer(payroll).data)


# ---------------------------------------------------------------------------
# 班次 / 考勤规则 / 节假日
# ---------------------------------------------------------------------------

def _shift(pk):
    return Shift.objects.filter(pk=pk).first() if pk else None


def _parse_query_date(request, key, default=None):
    raw = request.GET.get(key)
    if not raw:
        return default
    try:
        return datetime.strptime(raw, '%Y-%m-%d').date()
    except ValueError as exc:
        raise ValueError(f'{key} 日期格式应为 YYYY-MM-DD') from exc


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def shift_list(request):
    qs = Shift.objects.all()
    if request.GET.get('q'):
        q = request.GET['q']
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), ShiftSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def shift_create(request):
    serializer = ShiftWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    missing = [field for field in ('code', 'name', 'start_time', 'end_time')
               if not data.get(field)]
    if missing:
        return _action_error(ValueError(f'缺少必填字段：{", ".join(missing)}'))
    code = data['code'].strip().upper()
    if Shift.objects.filter(code=code).exists():
        return _action_error(ValueError('班次编码已存在'))
    shift = Shift.objects.create(
        code=code, name=data['name'].strip()[:100],
        start_time=data['start_time'], end_time=data['end_time'],
        break_minutes=data.get('break_minutes', 0),
        late_grace_minutes=data.get('late_grace_minutes', 0),
        early_grace_minutes=data.get('early_grace_minutes', 0),
        note=(data.get('note') or '')[:300],
    )
    return Response(ShiftSerializer(shift).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def shift_detail(request, pk):
    shift = _shift(pk)
    if shift is None:
        return Response({'error': '班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(ShiftSerializer(shift).data)
    if not _has(request, 'hr:attendance:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        shift.is_active = False
        shift.save(update_fields=['is_active', 'updated_at'])
        return Response({'ok': True})
    serializer = ShiftWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    for field, value in serializer.validated_data.items():
        if field == 'code':
            value = value.strip().upper()
            if Shift.objects.filter(code=value).exclude(pk=shift.pk).exists():
                return _action_error(ValueError('班次编码已存在'))
        setattr(shift, field, value)
    shift.save()
    return Response(ShiftSerializer(shift).data)


@api_view(['GET', 'PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def attendance_rule(request):
    rule = attendance_service.get_rule()
    if request.method == 'GET':
        return Response(AttendanceRuleSerializer(rule).data)
    if not _has(request, 'hr:attendance:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AttendanceRuleSerializer(rule, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    rule = serializer.save()
    if rule.standard_days <= 0 or rule.daily_hours <= 0:
        return _action_error(ValueError('标准出勤天数与日工时必须大于 0'))
    return Response(AttendanceRuleSerializer(rule).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def holiday_list(request):
    qs = Holiday.objects.all()
    year = request.GET.get('year')
    if year:
        try:
            qs = qs.filter(date__year=int(year))
        except (TypeError, ValueError):
            return _action_error(ValueError('year 必须是整数'))
    return _paginate(request, qs.order_by('date'), HolidaySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def holiday_create(request):
    day = request.data.get('date')
    name = (request.data.get('name') or '').strip()
    kind = request.data.get('kind') or Holiday.Kind.HOLIDAY
    if not day or not name:
        return _action_error(ValueError('日期与名称不能为空'))
    if kind not in Holiday.Kind.values:
        return _action_error(ValueError('节假日类型不合法'))
    holiday, _ = Holiday.objects.update_or_create(
        date=day, defaults={'name': name[:100], 'kind': kind})
    return Response(HolidaySerializer(holiday).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def holiday_delete(request, pk):
    Holiday.objects.filter(pk=pk).delete()
    return Response({'ok': True})


# ---------------------------------------------------------------------------
# 排班 / 打卡 / 月度汇总
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def shift_assignment_list(request):
    try:
        start = _parse_query_date(request, 'start') or timezone.localdate().replace(day=1)
        end = _parse_query_date(request, 'end') or timezone.localdate()
    except ValueError as exc:
        return _action_error(exc)
    qs = ShiftAssignment.objects.select_related('employee', 'shift').filter(
        date__gte=start, date__lte=end)
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    return _paginate(request, qs.order_by('date', 'employee_id'), ShiftAssignmentSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def shift_assignment_create(request):
    serializer = ShiftAssignmentWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    employee = User.objects.filter(pk=data.get('employee_id')).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    day = data.get('date')
    if day is None:
        return _action_error(ValueError('排班日期不能为空'))
    shift = _shift(data.get('shift_id'))
    if data.get('shift_id') and shift is None:
        return _action_error(ValueError('班次不存在'))
    assignment, _ = ShiftAssignment.objects.update_or_create(
        employee=employee, date=day,
        defaults={'shift': shift, 'note': (data.get('note') or '')[:200]},
    )
    return Response(
        ShiftAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def shift_assignment_detail(request, pk):
    assignment = ShiftAssignment.objects.filter(pk=pk).first()
    if assignment is None:
        return Response({'error': '排班不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'DELETE':
        assignment.delete()
        return Response({'ok': True})
    serializer = ShiftAssignmentWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if 'employee_id' in data:
        employee = User.objects.filter(pk=data['employee_id']).first()
        if employee is None:
            return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
        assignment.employee = employee
    if 'shift_id' in data:
        assignment.shift = _shift(data['shift_id'])
        if data['shift_id'] and assignment.shift is None:
            return _action_error(ValueError('班次不存在'))
    if 'date' in data:
        assignment.date = data['date']
    if 'note' in data:
        assignment.note = (data['note'] or '')[:200]
    assignment.save()
    return Response(ShiftAssignmentSerializer(assignment).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def attendance_list(request):
    try:
        start = _parse_query_date(request, 'start') or timezone.localdate().replace(day=1)
        end = _parse_query_date(request, 'end') or timezone.localdate()
    except ValueError as exc:
        return _action_error(exc)
    qs = AttendanceRecord.objects.select_related('employee', 'shift').filter(
        date__gte=start, date__lte=end)
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-date', 'employee_id'), AttendanceRecordSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def attendance_punch(request):
    serializer = AttendancePunchSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    employee = User.objects.filter(pk=data.get('employee_id')).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    day = data.get('date')
    if day is None:
        return _action_error(ValueError('打卡日期不能为空'))
    kwargs = {}
    for key in ('check_in', 'check_out'):
        if key in data:
            kwargs[key] = data[key]
    if 'shift_id' in data:
        shift = _shift(data['shift_id'])
        if data['shift_id'] and shift is None:
            return _action_error(ValueError('班次不存在'))
        kwargs['shift'] = shift
    if 'source' in data:
        kwargs['source'] = data['source']
    if 'note' in data:
        kwargs['note'] = data['note']
    if not kwargs:
        return _action_error(ValueError('没有需要保存的打卡信息'))
    record = attendance_service.punch(employee, day, **kwargs)
    return Response(AttendanceRecordSerializer(record).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def attendance_generate(request):
    try:
        start = datetime.strptime(
            request.data.get('start') or '', '%Y-%m-%d').date()
        end = datetime.strptime(
            request.data.get('end') or '', '%Y-%m-%d').date()
    except ValueError:
        return _action_error(ValueError('起止日期格式应为 YYYY-MM-DD'))
    if end < start:
        return _action_error(ValueError('结束日期不能早于开始日期'))
    result = attendance_service.generate_records(
        start, end, employee_ids=request.data.get('employee_ids'))
    return Response(result)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_any_permission(*ATTENDANCE_READ_KEYS)
def attendance_summary_list(request):
    period = (request.GET.get('period') or timezone.localdate().strftime('%Y%m')).strip()
    qs = AttendanceMonthlySummary.objects.select_related('employee').filter(period=period)
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    return _paginate(request, qs.order_by('employee_id'), AttendanceSummarySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:attendance:manage')
def attendance_summary_generate(request):
    period = (request.data.get('period') or '').strip()
    try:
        rows = attendance_service.generate_monthly_summary(
            period, employee_ids=request.data.get('employee_ids'))
    except ValueError as exc:
        return _action_error(exc)
    return Response({
        'period': period,
        'count': len(rows),
        'results': AttendanceSummarySerializer(rows, many=True).data,
    })


# ---------------------------------------------------------------------------
# 请假 / 加班
# ---------------------------------------------------------------------------

def _leave(pk):
    return LeaveRequest.objects.select_related('employee', 'approved_by').filter(pk=pk).first()


def _overtime(pk):
    return OvertimeRequest.objects.select_related('employee', 'approved_by').filter(pk=pk).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:leave:view')
def leave_list(request):
    qs = LeaveRequest.objects.select_related('employee', 'approved_by')
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-start_at', '-id'), LeaveRequestSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:leave:manage')
def leave_create(request):
    serializer = LeaveWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    employee = User.objects.filter(pk=data.get('employee_id')).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        leave = attendance_service.create_leave(
            employee, leave_type=data.get('leave_type', LeaveRequest.LeaveType.PERSONAL),
            start_at=data.get('start_at'), end_at=data.get('end_at'),
            days=data.get('days'), reason=data.get('reason', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(LeaveRequestSerializer(leave).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:leave:view')
def leave_detail(request, pk):
    leave = _leave(pk)
    if leave is None:
        return Response({'error': '请假申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(LeaveRequestSerializer(leave).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:leave:approve')
def leave_action(request, pk):
    leave = _leave(pk)
    if leave is None:
        return Response({'error': '请假申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    action = request.data.get('action')
    try:
        if action == 'approve':
            leave = attendance_service.approve_leave(leave, operator=request.user)
        elif action == 'reject':
            leave = attendance_service.reject_leave(leave, operator=request.user)
        elif action == 'cancel':
            leave = attendance_service.cancel_leave(leave)
        else:
            return _action_error(ValueError('action 应为 approve/reject/cancel'))
    except ValueError as exc:
        return _action_error(exc)
    return Response(LeaveRequestSerializer(leave).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:overtime:view')
def overtime_list(request):
    qs = OvertimeRequest.objects.select_related('employee', 'approved_by')
    if request.GET.get('employee_id'):
        qs = qs.filter(employee_id=request.GET['employee_id'])
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-date', '-id'), OvertimeRequestSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:overtime:manage')
def overtime_create(request):
    serializer = OvertimeWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    employee = User.objects.filter(pk=data.get('employee_id')).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        overtime = attendance_service.create_overtime(
            employee, day=data.get('date'), start_time=data.get('start_time'),
            end_time=data.get('end_time'),
            kind=data.get('kind', OvertimeRequest.Kind.WEEKDAY),
            reason=data.get('reason', ''), hours=data.get('hours'),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(OvertimeRequestSerializer(overtime).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:overtime:approve')
def overtime_action(request, pk):
    overtime = _overtime(pk)
    if overtime is None:
        return Response({'error': '加班申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    action = request.data.get('action')
    try:
        if action == 'approve':
            overtime = attendance_service.approve_overtime(overtime, operator=request.user)
        elif action == 'reject':
            overtime = attendance_service.reject_overtime(overtime, operator=request.user)
        elif action == 'cancel':
            overtime = attendance_service.cancel_overtime(overtime)
        else:
            return _action_error(ValueError('action 应为 approve/reject/cancel'))
    except ValueError as exc:
        return _action_error(exc)
    return Response(OvertimeRequestSerializer(overtime).data)


# ---------------------------------------------------------------------------
# 个税档案
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:tax:view')
def tax_profile_list(request):
    qs = EmployeeTaxProfile.objects.select_related('employee')
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(
            Q(employee__username__icontains=q) | Q(employee__first_name__icontains=q)
            | Q(employee__last_name__icontains=q))
    return _paginate(request, qs.order_by('employee_id'), EmployeeTaxProfileSerializer)


@api_view(['GET', 'PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('hr:tax:view')
def tax_profile_detail(request, employee_id):
    employee = User.objects.filter(pk=employee_id).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    profile = EmployeeTaxProfile.objects.filter(employee=employee).first()
    if request.method == 'GET':
        if profile is None:
            profile = EmployeeTaxProfile(employee=employee)
        return Response(EmployeeTaxProfileSerializer(profile).data)
    if not _has(request, 'hr:tax:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = EmployeeTaxProfileWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    if profile is None:
        profile = EmployeeTaxProfile.objects.create(employee=employee)
    for field, value in serializer.validated_data.items():
        setattr(profile, field, value)
    profile.save()
    return Response(EmployeeTaxProfileSerializer(profile).data)
