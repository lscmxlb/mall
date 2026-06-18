from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from .models import FormInput, FormInputData
from .serializers import FormInputSerializer, FormInputDataSerializer, FormSubmitSerializer


# --- Public APIs ---
@api_view(['GET'])
@permission_classes([AllowAny])
def form_list_public(request):
    forms = FormInput.objects.filter(status='active')
    serializer = FormInputSerializer(forms, many=True)
    return Response({'count': forms.count(), 'results': serializer.data})


@api_view(['GET'])
@permission_classes([AllowAny])
def form_detail_public(request, form_code):
    try:
        form = FormInput.objects.get(form_code=form_code, status='active')
        return Response(FormInputSerializer(form).data)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=404)


@api_view(['POST'])
@permission_classes([AllowAny])
def form_submit(request, form_code):
    try:
        form = FormInput.objects.get(form_code=form_code, status='active')
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=404)

    serializer = FormSubmitSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    submission = FormInputData.objects.create(
        form=form,
        user=request.user if request.user.is_authenticated else None,
        data=serializer.validated_data['data'],
        ip_address=request.META.get('REMOTE_ADDR', ''),
    )
    form.submit_count += 1
    form.save()
    return Response({'message': '提交成功', 'id': submission.id}, status=status.HTTP_201_CREATED)


# --- Admin APIs ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_list(request):
    forms = FormInput.objects.all()
    serializer = FormInputSerializer(forms, many=True)
    return Response({'count': forms.count(), 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_create(request):
    serializer = FormInputSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_update(request, pk):
    try:
        form = FormInput.objects.get(pk=pk)
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=404)
    serializer = FormInputSerializer(form, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_delete(request, pk):
    try:
        form = FormInput.objects.get(pk=pk)
        form.delete()
        return Response({'message': '删除成功'})
    except FormInput.DoesNotExist:
        return Response({'error': '表单不存在'}, status=404)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_submissions(request, form_id):
    submissions = FormInputData.objects.filter(form_id=form_id)
    serializer = FormInputDataSerializer(submissions, many=True)
    return Response({'count': submissions.count(), 'results': serializer.data})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def form_submission_delete(request, pk):
    try:
        sub = FormInputData.objects.get(pk=pk)
        sub.delete()
        return Response({'message': '删除成功'})
    except FormInputData.DoesNotExist:
        return Response({'error': '记录不存在'}, status=404)
