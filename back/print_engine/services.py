"""打印服务：模板解析、归档落盘（M4-5）。"""
import hashlib
import uuid

from django.core.files.base import ContentFile
from django.utils import timezone

from . import renderer
from .models import PrintArchive, PrintFormat
from .sources import build_context, load_document


def resolve_format(doc_type, format_id=None):
    """指定模板 → 默认模板 → 该单据类型首个启用模板。"""
    if format_id:
        return PrintFormat.objects.filter(pk=format_id, is_active=True).first()
    return (
        PrintFormat.objects.filter(doc_type=doc_type, is_active=True)
        .order_by('-is_default', 'id')
        .first()
    )


def prepare(doc_type, object_id, format_id=None):
    """返回 (format, context)；任一缺失即视为不可打印。"""
    document = load_document(doc_type, object_id)
    if document is None:
        return None, None
    fmt = resolve_format(doc_type, format_id)
    if fmt is None:
        return None, None
    ctx = build_context(doc_type, document)
    ctx['doc_type'] = doc_type
    ctx['object_id'] = document.pk
    return fmt, ctx


def archive_document(fmt, doc_type, object_id, ctx, user, document=None):
    pdf_bytes = renderer.render_pdf(fmt, ctx)
    checksum = hashlib.sha256(pdf_bytes).hexdigest()
    stamp = timezone.localtime().strftime('%Y%m%d%H%M%S')
    doc_no = str(ctx.get('doc_no') or '')
    filename = f'{doc_type}-{doc_no or object_id}-{stamp}.pdf'
    archive = PrintArchive(
        format=fmt,
        archive_no=f'PA{stamp}{uuid.uuid4().hex[:6].upper()}',
        doc_type=doc_type,
        object_id=object_id,
        doc_no=doc_no,
        title=fmt.title or fmt.name,
        file_size=len(pdf_bytes),
        checksum=checksum,
        created_by=user if getattr(user, 'is_authenticated', False) else None,
    )
    archive.file.save(filename, ContentFile(pdf_bytes), save=False)
    archive.save()
    return archive
