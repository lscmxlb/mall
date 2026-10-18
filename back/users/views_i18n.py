"""多语言（P3 重建）：语言、翻译键、翻译值与公开词典。

翻译键以「源文案」为键（source-keyed），默认语言无需翻译；其他语言缺失时回退源文案。
"""
import re
from collections import Counter

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from roles.permissions import require_permission

from .models_p3 import Language, Translation, TranslationKey

LOCALE_RE = re.compile(r'^[A-Za-z]{2,8}(-[A-Za-z0-9]{2,8})?$')
admin_auth = [TokenAuthentication, SessionAuthentication]


def _language_payload(language):
    return {
        'id': language.id,
        'code': language.code,
        'name': language.name,
        'is_default': language.is_default,
        'is_active': language.is_active,
        'sort_order': language.sort_order,
        'created_at': language.created_at,
    }


def _ensure_single_default(language):
    if language.is_default:
        Language.objects.exclude(pk=language.pk).filter(is_default=True).update(is_default=False)


def _validate_language_payload(payload, instance=None):
    errors = {}
    code = str(payload.get('code', instance.code if instance else '')).strip()
    name = str(payload.get('name', instance.name if instance else '')).strip()
    if not code:
        errors['code'] = '语言代码不能为空'
    elif not LOCALE_RE.match(code):
        errors['code'] = '语言代码格式如 zh-CN、en-US'
    elif Language.objects.exclude(pk=instance.pk if instance else None).filter(code=code).exists():
        errors['code'] = '语言代码已存在'
    if not name:
        errors['name'] = '语言名称不能为空'
    return errors, code, name


# ---------------------------------------------------------------------------
# 公开词典
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([AllowAny])
def language_list_public(request):
    languages = Language.objects.filter(is_active=True).order_by('sort_order', 'id')
    return Response({'count': languages.count(), 'results': [_language_payload(item) for item in languages]})


@api_view(['GET'])
@permission_classes([AllowAny])
def messages_public(request, locale):
    language = Language.objects.filter(code__iexact=locale, is_active=True).first()
    if language is None:
        return Response({'error': '语言不存在或未启用'}, status=status.HTTP_404_NOT_FOUND)
    messages = (
        Translation.objects.filter(language=language)
        .exclude(value='')
        .values_list('key__key', 'value')
    )
    return Response({
        'locale': language.code,
        'name': language.name,
        'is_default': language.is_default,
        'messages': {key: value for key, value in messages},
    })


# ---------------------------------------------------------------------------
# 语言管理
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes(admin_auth)
@require_permission('core:language:view')
def language_list_admin(request):
    counts = dict(
        Translation.objects.exclude(value='')
        .values_list('language_id')
        .annotate(n=Count('id'))
    )
    languages = Language.objects.order_by('-is_default', 'sort_order', 'id')
    results = []
    for item in languages:
        results.append({**_language_payload(item), 'translation_count': counts.get(item.id, 0)})
    return Response({'count': len(results), 'results': results})


@api_view(['POST'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def language_create(request):
    errors, code, name = _validate_language_payload(request.data)
    if errors:
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)
    if not Language.objects.exists():
        request.data['is_default'] = True
    payload = {
        'code': code,
        'name': name,
        'is_active': bool(request.data.get('is_active', True)),
        'sort_order': int(request.data.get('sort_order') or 0),
        'is_default': bool(request.data.get('is_default', False)),
    }
    with transaction.atomic():
        language = Language.objects.create(**payload)
        _ensure_single_default(language)
    return Response(_language_payload(language), status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def language_update(request, pk):
    language = Language.objects.filter(pk=pk).first()
    if language is None:
        return Response({'error': '语言不存在'}, status=status.HTTP_404_NOT_FOUND)
    errors, code, name = _validate_language_payload(request.data, instance=language)
    if errors:
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)
    next_default = bool(request.data.get('is_default', language.is_default))
    next_active = bool(request.data.get('is_active', language.is_active))
    if language.is_default and not next_default:
        return Response({'error': '不能取消唯一默认语言，请先设置其他默认语言'}, status=status.HTTP_400_BAD_REQUEST)
    if language.is_default and not next_active:
        return Response({'error': '默认语言不能停用'}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        language.code = code
        language.name = name
        language.is_active = next_active
        language.sort_order = int(request.data.get('sort_order', language.sort_order) or 0)
        language.is_default = next_default
        language.save()
        _ensure_single_default(language)
    return Response(_language_payload(language))


@api_view(['DELETE'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def language_delete(request, pk):
    language = Language.objects.filter(pk=pk).first()
    if language is None:
        return Response({'error': '语言不存在'}, status=status.HTTP_404_NOT_FOUND)
    if language.is_default:
        return Response({'error': '默认语言不能删除'}, status=status.HTTP_400_BAD_REQUEST)
    language.delete()
    return Response({'message': '删除成功'})


# ---------------------------------------------------------------------------
# 词条与翻译管理
# ---------------------------------------------------------------------------

def _key_payload(key, translations=None):
    return {
        'id': key.id,
        'key': key.key,
        'module': key.module,
        'description': key.description,
        'created_at': key.created_at,
        'translations': translations or {},
    }


@api_view(['GET'])
@authentication_classes(admin_auth)
@require_permission('core:language:view')
def catalog_list(request):
    """词条 + 指定目标语言的翻译值（管理页矩阵编辑）。"""
    language_code = (request.query_params.get('language') or '').strip()
    language = None
    if language_code:
        language = Language.objects.filter(code__iexact=language_code).first()
        if language is None:
            return Response({'error': '语言不存在'}, status=status.HTTP_404_NOT_FOUND)

    keys = TranslationKey.objects.all()
    keyword = (request.query_params.get('search') or '').strip()
    if keyword:
        keys = keys.filter(Q(key__icontains=keyword) | Q(description__icontains=keyword))
    module = (request.query_params.get('module') or '').strip()
    if module:
        keys = keys.filter(module=module)

    total = keys.count()
    translated = 0
    values = {}
    if language is not None:
        translated = Translation.objects.filter(language=language).exclude(value='').filter(
            key__in=keys.values('id'),
        ).count()
        for key_id, value in Translation.objects.filter(language=language, key__in=keys.values('id')).values_list('key_id', 'value'):
            values[key_id] = value

    try:
        page = max(int(request.query_params.get('page', 1)), 1)
        page_size = min(max(int(request.query_params.get('page_size', 20)), 1), 200)
    except (TypeError, ValueError):
        page, page_size = 1, 20
    start = (page - 1) * page_size
    rows = keys.order_by('module', 'key')[start:start + page_size]

    modules = sorted(set(TranslationKey.objects.values_list('module', flat=True)))
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'translated': translated,
        'modules': modules,
        'language': _language_payload(language) if language else None,
        'results': [_key_payload(key, {language.code: values.get(key.id, '')} if language else {}) for key in rows],
    })


@api_view(['POST'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def key_create(request):
    key_value = str(request.data.get('key') or '').strip()
    if not key_value:
        return Response({'error': '词条内容不能为空'}, status=status.HTTP_400_BAD_REQUEST)
    if len(key_value) > 500:
        return Response({'error': '词条内容不能超过 500 字'}, status=status.HTTP_400_BAD_REQUEST)
    if TranslationKey.objects.filter(key=key_value).exists():
        return Response({'error': '词条已存在'}, status=status.HTTP_400_BAD_REQUEST)
    key = TranslationKey.objects.create(
        key=key_value,
        module=str(request.data.get('module') or 'common').strip() or 'common',
        description=str(request.data.get('description') or '').strip(),
    )
    return Response(_key_payload(key), status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def key_update(request, pk):
    key = TranslationKey.objects.filter(pk=pk).first()
    if key is None:
        return Response({'error': '词条不存在'}, status=status.HTTP_404_NOT_FOUND)
    if 'module' in request.data:
        key.module = str(request.data.get('module') or 'common').strip() or 'common'
    if 'description' in request.data:
        key.description = str(request.data.get('description') or '').strip()
    key.save()
    return Response(_key_payload(key))


@api_view(['DELETE'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def key_delete(request, pk):
    key = TranslationKey.objects.filter(pk=pk).first()
    if key is None:
        return Response({'error': '词条不存在'}, status=status.HTTP_404_NOT_FOUND)
    key.delete()
    return Response({'message': '删除成功'})


@api_view(['POST'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def translation_save(request):
    """保存单个翻译值：{key_id | key, language_id | language, value}。"""
    key_id = request.data.get('key_id')
    key_value = str(request.data.get('key') or '').strip()
    language_id = request.data.get('language_id')
    language_code = str(request.data.get('language') or '').strip()
    if key_id:
        key = TranslationKey.objects.filter(pk=key_id).first()
    else:
        key = TranslationKey.objects.filter(key=key_value).first()
    if key is None:
        return Response({'error': '词条不存在'}, status=status.HTTP_404_NOT_FOUND)
    if language_id:
        language = Language.objects.filter(pk=language_id).first()
    else:
        language = Language.objects.filter(code__iexact=language_code).first()
    if language is None:
        return Response({'error': '语言不存在'}, status=status.HTTP_404_NOT_FOUND)
    value = str(request.data.get('value') or '')
    translation, created = Translation.objects.update_or_create(
        key=key, language=language, defaults={'value': value},
    )
    return Response(
        {'id': translation.id, 'key': key.key, 'language': language.code, 'value': translation.value},
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['POST'])
@authentication_classes(admin_auth)
@require_permission('core:language:update')
def catalog_bulk_save(request):
    """批量保存：{language: code, items: [{key_id, value}]} 或 {language, module, entries: {key: value}}。"""
    language_code = str(request.data.get('language') or '').strip()
    language = Language.objects.filter(code__iexact=language_code).first()
    if language is None:
        return Response({'error': '语言不存在'}, status=status.HTTP_404_NOT_FOUND)
    items = request.data.get('items')
    entries = request.data.get('entries')
    module = str(request.data.get('module') or 'common').strip() or 'common'
    saved = 0
    created_keys = 0
    with transaction.atomic():
        if isinstance(items, list):
            key_map = {key.id: key for key in TranslationKey.objects.filter(pk__in=[item.get('key_id') for item in items if item.get('key_id')])}
            for item in items:
                key = key_map.get(item.get('key_id'))
                if key is None:
                    continue
                Translation.objects.update_or_create(
                    key=key, language=language, defaults={'value': str(item.get('value') or '')},
                )
                saved += 1
        elif isinstance(entries, dict):
            for raw_key, raw_value in entries.items():
                key_value = str(raw_key).strip()
                if not key_value or len(key_value) > 500:
                    continue
                key, created = TranslationKey.objects.get_or_create(
                    key=key_value, defaults={'module': module},
                )
                created_keys += int(created)
                Translation.objects.update_or_create(
                    key=key, language=language, defaults={'value': str(raw_value or '')},
                )
                saved += 1
        else:
            return Response({'error': 'items 或 entries 需提供其一'}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'saved': saved, 'created_keys': created_keys, 'language': language.code})
