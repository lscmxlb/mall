"""打印引擎 API（M4-5）：模板配置、PDF/HTML/Excel 渲染、归档。"""
from django.http import FileResponse, HttpResponse
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import renderer, services
from .models import PrintArchive, PrintFormat, PrintFormatItem
from .serializers import (
    PrintArchiveSerializer,
    PrintFormatSerializer,
    PrintFormatWriteSerializer,
)


def _replace_items(fmt, items):
    fmt.items.all().delete()
    for item in items:
        PrintFormatItem.objects.create(format=fmt, **item)


def _prepare_or_error(request):
    data = request.data if isinstance(request.data, dict) else {}
    doc_type = data.get('doc_type')
    try:
        object_id = int(data.get('object_id') or 0)
    except (TypeError, ValueError):
        object_id = 0
    format_id = data.get('format_id')
    if not doc_type or not object_id:
        return None, Response(
            {'error': 'doc_type 与 object_id 必填'}, status=status.HTTP_400_BAD_REQUEST)
    fmt, ctx = services.prepare(doc_type, object_id, format_id)
    if fmt is None:
        return None, Response(
            {'error': '单据、模板不存在或模板已停用'}, status=status.HTTP_404_NOT_FOUND)
    return (fmt, ctx, doc_type, object_id), None


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:format:view')
def format_list(request):
    qs = PrintFormat.objects.prefetch_related('items')
    doc_type = request.GET.get('doc_type')
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    serializer = PrintFormatSerializer(qs.order_by('doc_type', '-is_default', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:format:manage')
def format_create(request):
    serializer = PrintFormatWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if PrintFormat.objects.filter(code=data['code']).exists():
        return Response({'error': '模板编码已存在'}, status=status.HTTP_400_BAD_REQUEST)
    fmt = PrintFormat.objects.create(
        code=data['code'],
        name=data['name'],
        doc_type=data['doc_type'],
        title=data.get('title', ''),
        paper_size=data.get('paper_size', 'A4'),
        orientation=data.get('orientation', 'portrait'),
        show_barcode=data.get('show_barcode', True),
        show_qrcode=data.get('show_qrcode', True),
        footer_note=data.get('footer_note', ''),
        is_active=data.get('is_active', True),
        is_default=data.get('is_default', False),
        created_by=request.user,
    )
    _replace_items(fmt, data.get('items', []))
    return Response(PrintFormatSerializer(fmt).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:format:manage')
def format_detail(request, pk):
    fmt = PrintFormat.objects.filter(pk=pk).first()
    if fmt is None:
        return Response({'error': '模板不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(PrintFormatSerializer(fmt).data)
    if request.method == 'DELETE':
        fmt.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = PrintFormatWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if PrintFormat.objects.filter(code=data['code']).exclude(pk=fmt.pk).exists():
        return Response({'error': '模板编码已存在'}, status=status.HTTP_400_BAD_REQUEST)
    fmt.code = data['code']
    fmt.name = data['name']
    fmt.doc_type = data['doc_type']
    fmt.title = data.get('title', '')
    fmt.paper_size = data.get('paper_size', 'A4')
    fmt.orientation = data.get('orientation', 'portrait')
    fmt.show_barcode = data.get('show_barcode', True)
    fmt.show_qrcode = data.get('show_qrcode', True)
    fmt.footer_note = data.get('footer_note', '')
    fmt.is_active = data.get('is_active', True)
    fmt.is_default = data.get('is_default', False)
    fmt.save()
    if data.get('items') is not None:
        _replace_items(fmt, data['items'])
    return Response(PrintFormatSerializer(fmt).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:document:print')
def render_pdf(request):
    prepared, error = _prepare_or_error(request)
    if error:
        return error
    fmt, ctx, doc_type, object_id = prepared
    pdf_bytes = renderer.render_pdf(fmt, ctx)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    disposition = 'attachment' if (request.data or {}).get('download') else 'inline'
    response['Content-Disposition'] = (
        f'{disposition}; filename="print-{doc_type}-{object_id}.pdf"'
    )
    return response


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:document:print')
def render_html(request):
    prepared, error = _prepare_or_error(request)
    if error:
        return error
    fmt, ctx, _, _ = prepared
    return Response({'html': renderer.render_html(fmt, ctx)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:document:print')
def render_excel(request):
    prepared, error = _prepare_or_error(request)
    if error:
        return error
    fmt, ctx, doc_type, object_id = prepared
    content = renderer.render_excel(fmt, ctx)
    response = HttpResponse(
        content,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = (
        f'attachment; filename="print-{doc_type}-{object_id}.xlsx"'
    )
    return response


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:archive:create')
def archive_create(request):
    prepared, error = _prepare_or_error(request)
    if error:
        return error
    fmt, ctx, doc_type, object_id = prepared
    archive = services.archive_document(fmt, doc_type, object_id, ctx, request.user)
    return Response(
        PrintArchiveSerializer(archive, context={'request': request}).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:archive:view')
def archive_list(request):
    qs = PrintArchive.objects.select_related('format', 'created_by')
    doc_type = request.GET.get('doc_type')
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    keyword = request.GET.get('keyword')
    if keyword:
        qs = qs.filter(doc_no__icontains=keyword)
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PrintArchiveSerializer(
        qs.order_by('-created_at')[start:start + page_size],
        many=True, context={'request': request},
    )
    return Response({'count': total, 'page': page, 'page_size': page_size,
                     'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('print:archive:view')
def archive_download(request, pk):
    archive = PrintArchive.objects.filter(pk=pk).first()
    if archive is None or not archive.file:
        return Response({'error': '归档不存在'}, status=status.HTTP_404_NOT_FOUND)
    return FileResponse(
        archive.file.open('rb'), as_attachment=True,
        filename=f'{archive.archive_no or "print"}.pdf',
    )
