"""文件服务网关（PLG-4）：阿里云 OSS 插件优先，未启用时本地存储降级。

- store_upload：接收上传文件 → 创建 MediaFile（OSS 落 external_url/storage_key，本地落 file）；
- 本地文件按租户分目录：MEDIA_ROOT/tenants/<租户编码>/<uuid><扩展名>；
- 插件启用后上传失败不回退本地（避免双写），异常交调用方转 400。
"""
import uuid

from django.core.files.base import ContentFile

from .models import MediaFile

PLUGIN_CODE = 'aliyun_oss'

_TYPE_PREFIXES = (('image/', 'image'), ('video/', 'video'), ('audio/', 'audio'))


def plugin_enabled(tenant):
    """租户是否已启用 OSS 插件（未解析到租户按未启用处理）。"""
    from service_plugins.models import TenantPlugin

    if tenant is None:
        return False
    status = (
        TenantPlugin.objects
        .filter(tenant=tenant, plugin__code=PLUGIN_CODE, plugin__is_active=True)
        .values_list('status', flat=True)
        .first()
    )
    return status == TenantPlugin.Status.ENABLED


def _guess_file_type(uploaded_file, declared=''):
    valid = {choice for choice, _ in MediaFile.FILE_TYPES}
    declared = (declared or '').strip()
    if declared in valid:
        return declared
    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower()
    for prefix, file_type in _TYPE_PREFIXES:
        if content_type.startswith(prefix):
            return file_type
    return 'other'


def _suffix(filename):
    if '.' in filename:
        return f'.{filename.rsplit(".", 1)[-1][:16]}'
    return ''


def store_upload(tenant, uploaded_file, *, title='', file_type='', uploaded_by=None):
    """上传文件并创建 MediaFile。返回已保存的 MediaFile 实例。"""
    content = uploaded_file.read()
    filename = (uploaded_file.name or '').strip() or 'upload.bin'
    media = MediaFile(
        title=((title or '').strip() or filename)[:200],
        file_type=_guess_file_type(uploaded_file, file_type),
        uploaded_by=uploaded_by if getattr(uploaded_by, 'is_authenticated', False) else None,
    )
    if plugin_enabled(tenant):
        from service_plugins.services import invoke_plugin

        result = invoke_plugin(tenant, PLUGIN_CODE, 'upload', {
            'filename': filename,
            'content': content,
            'content_type': getattr(uploaded_file, 'content_type', '') or '',
        })
        media.external_url = result.get('url', '')
        media.storage_key = result.get('key', '')
        media.save()
        return media

    tenant_code = getattr(tenant, 'code', '') or 'default'
    media.file.save(f'{tenant_code}/{uuid.uuid4().hex}{_suffix(filename)}', ContentFile(content), save=False)
    media.save()
    return media
