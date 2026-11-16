"""HR API（M4-7）：职类/职位/任职/薪资项/薪资单。"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.exceptions import DocActionError, InvalidActionError
from roles.permissions import require_permission

from . import services
from .models import Job, JobAssignment, JobCategory, Payroll, PayrollType
from .serializers import (
    EmployeeSerializer,
    JobAssignmentSerializer,
    JobAssignmentWriteSerializer,
    JobCategorySerializer,
    JobCategoryWriteSerializer,
    JobSerializer,
    JobWriteSerializer,
    PayrollGenerateSerializer,
    PayrollListSerializer,
    PayrollSerializer,
    PayrollTypeSerializer,
    PayrollTypeWriteSerializer,
)

User = get_user_model()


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
