import secrets

from django.db.models import F
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response

from .models import FormInput, FormInputData
from .schema import validate_submission
from .serializers import (
    FormInputDataSerializer,
    FormInputSerializer,
    FormPublicSerializer,
)


def _paginate(items, request, default_size=20):
    try:
        page = max(int(request.query_params.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = min(max(int(request.query_params.get('page_size', default_size)), 1), 100)
    except (TypeError, ValueError):
        page_size = default_size
    total = items.count()
    start = (page - 1) * page_size
    return {
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': items[start:start + page_size],
    }


def _generate_form_code():
    for _ in range(20):
        code = f'form_{secrets.token_hex(4)}'
        if not FormInput.objects.filter(form_code=code).exists():
            return code
    raise RuntimeError('无法生成表单标识')


# --- Public APIs ---
@api_view(['GET'])
@permission_classes([AllowAny])
def form_list_public(request):
    forms = FormInput.objects.filter(status='active').only(
        'id', 'name', 'form_code', 'form_type', 'description', 'fields',
    )
    return Response({'count': forms.count(), 'results': FormPublicSerializer(forms, many=True).data})


@api_view(['GET'])
@permission_classes([AllowAny])
def form_detail_public(request, form_code):
    try:
        form = FormInput.objects.get(form_code=form_code, status='active')
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在或未发布'}, status=status.HTTP_404_NOT_FOUND)
    return Response(FormPublicSerializer(form).data)


@api_view(['POST'])
@permission_classes([AllowAny])
def form_submit(request, form_code):
    try:
        form = FormInput.objects.get(form_code=form_code, status='active')
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在或未发布'}, status=status.HTTP_404_NOT_FOUND)

    payload = request.data.get('data', request.data)
    cleaned = validate_submission(form.fields or [], payload)
    submission = FormInputData.objects.create(
        form=form,
        user=request.user if request.user.is_authenticated else None,
        data=cleaned,
        ip_address=request.META.get('REMOTE_ADDR', ''),
    )
    FormInput.objects.filter(pk=form.pk).update(submit_count=F('submit_count') + 1)
    return Response(
        {'message': '提交成功', 'id': submission.id, 'data': cleaned},
        status=status.HTTP_201_CREATED,
    )


# --- Admin APIs ---
admin_auth = [TokenAuthentication, SessionAuthentication]


@api_view(['GET'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_list(request):
    forms = FormInput.objects.all()
    keyword = (request.query_params.get('search') or '').strip()
    if keyword:
        forms = forms.filter(name__icontains=keyword) | forms.filter(form_code__icontains=keyword)
    form_status = (request.query_params.get('status') or '').strip()
    if form_status:
        forms = forms.filter(status=form_status)
    page = _paginate(forms, request)
    page['results'] = FormInputSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_create(request):
    payload = request.data.copy()
    if not (payload.get('form_code') or '').strip():
        payload['form_code'] = _generate_form_code()
    serializer = FormInputSerializer(data=payload)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_detail(request, pk):
    try:
        form = FormInput.objects.get(pk=pk)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(FormInputSerializer(form).data)
    serializer = FormInputSerializer(form, data=request.data, partial=request.method == 'PATCH')
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_delete(request, pk):
    try:
        form = FormInput.objects.get(pk=pk)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=status.HTTP_404_NOT_FOUND)
    form.delete()
    return Response({'message': '删除成功'})


@api_view(['POST'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_set_status(request, pk):
    try:
        form = FormInput.objects.get(pk=pk)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=status.HTTP_404_NOT_FOUND)
    new_status = request.data.get('status')
    if new_status not in dict(FormInput.STATUS_CHOICES):
        return Response({'error': '状态无效'}, status=status.HTTP_400_BAD_REQUEST)
    if new_status == 'active' and not (form.fields or []):
        return Response({'error': '表单尚未添加字段，无法发布'}, status=status.HTTP_400_BAD_REQUEST)
    form.status = new_status
    form.save(update_fields=['status', 'updated_at'])
    return Response(FormInputSerializer(form).data)


@api_view(['GET'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_submissions(request, form_id):
    try:
        form = FormInput.objects.get(pk=form_id)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=status.HTTP_404_NOT_FOUND)
    submissions = FormInputData.objects.filter(form=form).select_related('user')
    page = _paginate(submissions, request)
    page['form'] = {'id': form.id, 'name': form.name, 'form_code': form.form_code, 'fields': form.fields}
    page['results'] = FormInputDataSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['DELETE'])
@authentication_classes(admin_auth)
@permission_classes([IsAdminUser])
def form_submission_delete(request, pk):
    try:
        sub = FormInputData.objects.get(pk=pk)
    except FormInputData.DoesNotExist:
        return Response({'error': '记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    form_id = sub.form_id
    sub.delete()
    FormInput.objects.filter(pk=form_id, submit_count__gt=0).update(submit_count=F('submit_count') - 1)
    return Response({'message': '删除成功'})
