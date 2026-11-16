"""导入导出 API（M4-14）。"""
from django.http import HttpResponse
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, parser_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import ImportFormat, ImportRun
from .serializers import (
    ImportFormatSerializer,
    ImportFormatWriteSerializer,
    ImportRunSerializer,
    ImportRunWriteSerializer,
)


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _obj(model, pk):
    return model.objects.filter(pk=pk).first() if pk else None


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:format:view')
def format_list(request):
    if request.method == 'POST':
        if not _has(request, 'impexp:format:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        serializer = ImportFormatWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = dict(serializer.validated_data)
        code = data.pop('code').strip().upper()
        fmt, _ = ImportFormat.objects.update_or_create(code=code, defaults=data)
        return Response(ImportFormatSerializer(fmt).data,
                        status=status.HTTP_201_CREATED)
    qs = ImportFormat.objects.all()
    target = request.GET.get('target')
    if target:
        qs = qs.filter(target=target)
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), ImportFormatSerializer)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:format:view')
def format_detail(request, pk):
    fmt = _obj(ImportFormat, pk)
    if fmt is None:
        return Response({'error': '导入格式不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(ImportFormatSerializer(fmt).data)
    if not _has(request, 'impexp:format:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        if fmt.runs.exists():
            fmt.is_active = False
            fmt.save(update_fields=['is_active'])
            return Response({'ok': True, 'deactivated': True})
        fmt.delete()
        return Response({'ok': True})
    serializer = ImportFormatWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    data.pop('code', None)
    for key, value in data.items():
        setattr(fmt, key, value)
    fmt.save()
    return Response(ImportFormatSerializer(fmt).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:run:view')
def run_list(request):
    qs = ImportRun.objects.select_related('format', 'created_by')
    fmt = request.GET.get('format')
    if fmt:
        qs = qs.filter(format_id=fmt)
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-id'), ImportRunSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:run:view')
def run_detail(request, pk):
    run = _obj(ImportRun.objects.select_related('format', 'created_by'), pk)
    if run is None:
        return Response({'error': '导入记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ImportRunSerializer(run).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@require_permission('impexp:run:execute')
def run_create(request):
    serializer = ImportRunWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    fmt = _obj(ImportFormat, data['format_id'])
    if fmt is None:
        return Response({'error': '导入格式不存在'}, status=status.HTTP_404_NOT_FOUND)
    if not fmt.is_active:
        return Response({'error': '导入格式已停用'}, status=status.HTTP_400_BAD_REQUEST)
    upload = request.FILES.get('file')
    try:
        run = services.run_import(
            fmt,
            text='' if upload else data.get('text', ''),
            file_bytes=upload.read() if upload else None,
            file_name=data.get('file_name') or (upload.name if upload else ''),
            operator=request.user,
        )
    except services.ImportFormatError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ImportRunSerializer(run).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:export:view')
def export_data(request):
    target = request.GET.get('target', 'partner')
    try:
        content = services.export_csv(target)
    except services.ImportFormatError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    response = HttpResponse(
        '\ufeff' + content, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{target}.csv"'
    return response


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('impexp:run:view')
def stats(request):
    return Response(services.format_stats())
