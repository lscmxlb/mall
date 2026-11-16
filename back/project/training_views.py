"""培训 API（M4-12）。"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import training_services as services
from .models import Training, TrainingClass, TrainingEnrollment
from .training_serializers import (
    ClassWriteSerializer,
    CompleteWriteSerializer,
    EnrollWriteSerializer,
    EnrollmentSerializer,
    TrainingClassSerializer,
    TrainingSerializer,
    TrainingWriteSerializer,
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


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def training_list(request):
    qs = Training.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), TrainingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:manage')
def training_create(request):
    serializer = TrainingWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        training = services.create_training(
            code=data.get('code', ''), name=data.get('name', ''),
            category=data.get('category', ''), description=data.get('description', ''),
            duration_hours=data.get('duration_hours', 0),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(TrainingSerializer(training).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def training_detail(request, pk):
    training = _obj(Training, pk)
    if training is None:
        return Response({'error': '培训课程不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(TrainingSerializer(training).data)
    if not _has(request, 'project:training:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_training(training)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    serializer = TrainingWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    data.pop('code', None)
    training = services.update_training(training, **data)
    return Response(TrainingSerializer(training).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def class_list(request):
    qs = TrainingClass.objects.select_related('training')
    if request.GET.get('training'):
        qs = qs.filter(training_id=request.GET['training'])
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('start_date', 'id'), TrainingClassSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:manage')
def class_create(request):
    serializer = ClassWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    training = _obj(Training, data['training_id'])
    if training is None:
        return Response({'error': '培训课程不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        training_class = services.create_class(
            training, name=data.get('name', ''), start_date=data.get('start_date'),
            end_date=data.get('end_date'), location=data.get('location', ''),
            instructor=data.get('instructor', ''), capacity=data.get('capacity', 30),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(
        TrainingClassSerializer(training_class).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def class_detail(request, pk):
    training_class = TrainingClass.objects.select_related('training').filter(pk=pk).first()
    if training_class is None:
        return Response({'error': '培训班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(TrainingClassSerializer(training_class).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:manage')
def class_action(request, pk, action):
    training_class = _obj(TrainingClass, pk)
    if training_class is None:
        return Response({'error': '培训班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        if action == 'open':
            services.open_class(training_class)
        elif action == 'close':
            services.close_class(training_class)
        elif action == 'cancel':
            services.cancel_class(training_class)
        else:
            return Response({'error': '不支持的操作'}, status=status.HTTP_400_BAD_REQUEST)
    except ValueError as exc:
        return _action_error(exc)
    return Response(TrainingClassSerializer(training_class).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def enrollment_list(request):
    qs = TrainingEnrollment.objects.select_related('training_class', 'employee')
    if request.GET.get('class'):
        qs = qs.filter(training_class_id=request.GET['class'])
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-enrolled_at'), EnrollmentSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:enroll')
def enrollment_create(request):
    serializer = EnrollWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    class_id = request.data.get('class_id') or request.data.get('training_class_id')
    training_class = _obj(TrainingClass, class_id)
    if training_class is None:
        return Response({'error': '培训班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    from django.contrib.auth import get_user_model

    employee = get_user_model().objects.filter(pk=data['employee_id']).first()
    if employee is None:
        return Response({'error': '员工不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        enrollment = services.enroll(
            training_class, employee, note=data.get('note', ''))
    except ValueError as exc:
        return _action_error(exc)
    return Response(EnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:enroll')
def enrollment_cancel(request, pk):
    enrollment = _obj(TrainingEnrollment, pk)
    if enrollment is None:
        return Response({'error': '报名记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.cancel_enrollment(enrollment)
    return Response(EnrollmentSerializer(enrollment).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:manage')
def enrollment_complete(request, pk):
    enrollment = _obj(TrainingEnrollment, pk)
    if enrollment is None:
        return Response({'error': '报名记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = CompleteWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        services.complete_enrollment(
            enrollment, score=serializer.validated_data.get('score'))
    except ValueError as exc:
        return _action_error(exc)
    return Response(EnrollmentSerializer(enrollment).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('project:training:view')
def training_stats(request):
    return Response(services.training_stats())
