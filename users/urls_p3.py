"""P3 API views for Language and Translation"""
from django.urls import path
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from users.models_p3 import Language, TranslationKey, Translation


@api_view(['GET'])
@permission_classes([AllowAny])
def language_list(request):
    languages = Language.objects.filter(is_active=True)
    data = [{'id': l.id, 'code': l.code, 'name': l.name, 'is_default': l.is_default} for l in languages]
    return Response({'count': len(data), 'results': data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def language_admin_list(request):
    languages = Language.objects.all()
    data = [{'id': l.id, 'code': l.code, 'name': l.name, 'is_default': l.is_default,
             'is_active': l.is_active, 'sort_order': l.sort_order, 'created_at': l.created_at} for l in languages]
    return Response({'count': len(data), 'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def language_create(request):
    lang = Language.objects.create(**request.data)
    return Response({'id': lang.id, 'message': '创建成功'}, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def language_update(request, pk):
    try:
        lang = Language.objects.get(pk=pk)
    except Language.DoesNotExist:
        return Response({'error': '不存在'}, status=404)
    for k, v in request.data.items():
        setattr(lang, k, v)
    lang.save()
    return Response({'id': lang.id, 'message': '更新成功'})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def language_delete(request, pk):
    try:
        Language.objects.get(pk=pk).delete()
        return Response({'message': '删除成功'})
    except Language.DoesNotExist:
        return Response({'error': '不存在'}, status=404)


# Translation APIs
@api_view(['GET'])
@permission_classes([AllowAny])
def translation_list(request):
    translations = Translation.objects.select_related('key', 'language').all()
    data = []
    for t in translations:
        data.append({
            'id': t.id,
            'key': {'id': t.key.id, 'key': t.key.key, 'module': t.key.module},
            'language': {'id': t.language.id, 'code': t.language.code, 'name': t.language.name},
            'value': t.value,
        })
    return Response({'count': len(data), 'results': data})


@api_view(['GET'])
@permission_classes([AllowAny])
def translation_by_locale(request, locale):
    try:
        lang = Language.objects.get(code=locale, is_active=True)
    except Language.DoesNotExist:
        return Response({'error': '语言不存在'}, status=404)
    translations = Translation.objects.filter(language=lang).select_related('key')
    data = {t.key.key: t.value for t in translations}
    return Response(data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def translation_create(request):
    key_id = request.data.pop('key_id')
    language_id = request.data.pop('language_id')
    try:
        key = TranslationKey.objects.get(pk=key_id)
        lang = Language.objects.get(pk=language_id)
    except (TranslationKey.DoesNotExist, Language.DoesNotExist):
        return Response({'error': '键或语言不存在'}, status=404)
    t, created = Translation.objects.update_or_create(key=key, language=lang, defaults={'value': request.data.get('value', '')})
    return Response({'id': t.id, 'message': '保存成功'}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def translation_update(request, pk):
    try:
        t = Translation.objects.get(pk=pk)
    except Translation.DoesNotExist:
        return Response({'error': '不存在'}, status=404)
    t.value = request.data.get('value', t.value)
    t.save()
    return Response({'id': t.id, 'message': '更新成功'})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def translation_delete(request, pk):
    try:
        Translation.objects.get(pk=pk).delete()
        return Response({'message': '删除成功'})
    except Translation.DoesNotExist:
        return Response({'error': '不存在'}, status=404)


urlpatterns = [
    # Language
    path('languages/', language_list, name='language_list'),
    path('admin/languages/', language_admin_list, name='language_admin_list'),
    path('admin/languages/create/', language_create, name='language_create'),
    path('admin/languages/<int:pk>/update/', language_update, name='language_update'),
    path('admin/languages/<int:pk>/delete/', language_delete, name='language_delete'),
    # Translation
    path('translations/', translation_list, name='translation_list'),
    path('translations/<str:locale>/', translation_by_locale, name='translation_by_locale'),
    path('admin/translations/create/', translation_create, name='translation_create'),
    path('admin/translations/<int:pk>/update/', translation_update, name='translation_update'),
    path('admin/translations/<int:pk>/delete/', translation_delete, name='translation_delete'),
]
