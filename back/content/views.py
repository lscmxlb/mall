from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import Category, Tag, MediaFile
from .serializers import MediaFileSerializer

MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB


# === Category ===

@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def category_list(request):
    """分类树形列表"""
    qs = Category.objects.filter(parent__isnull=True).order_by('name')
    data = []
    for cat in qs:
        data.append(_build_category_tree(cat))
    return Response({'results': data})


def _build_category_tree(cat, depth=0):
    children = Category.objects.filter(parent=cat).order_by('name')
    return {
        'id': cat.id,
        'name': cat.name,
        'slug': cat.slug,
        'description': cat.description,
        'parent_id': cat.parent_id,
        'depth': depth,
        'children': [_build_category_tree(c, depth + 1) for c in children],
    }


@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def category_all_flat(request):
    """全部分类（平铺，用于下拉选择）"""
    qs = Category.objects.all().order_by('name')
    data = []
    for cat in qs:
        depth = 0
        parent = cat.parent
        visited = {cat.id}
        while parent:
            if parent.id in visited:
                break
            visited.add(parent.id)
            depth += 1
            parent = parent.parent
        prefix = '— ' * depth
        data.append({
            'id': cat.id,
            'name': f'{prefix}{cat.name}' if depth else cat.name,
            'parent_id': cat.parent_id,
        })
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def category_create(request):
    """创建分类"""
    data = request.data
    if not data.get('name'):
        return Response({'error': '分类名称不能为空'}, status=400)
    parent_id = data.get('parent_id')
    parent = None
    if parent_id:
        try:
            parent = Category.objects.get(id=parent_id)
        except Category.DoesNotExist:
            return Response({'error': '父分类不存在'}, status=400)
    cat = Category.objects.create(
        name=data['name'],
        slug=data.get('slug', ''),
        description=data.get('description', ''),
        parent=parent,
    )
    return Response({'message': '分类已创建', 'id': cat.id, 'slug': cat.slug}, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def category_update(request, pk):
    """更新分类"""
    try:
        cat = Category.objects.get(id=pk)
    except Category.DoesNotExist:
        return Response({'error': '分类不存在'}, status=404)
    data = request.data
    if 'name' in data:
        cat.name = data['name']
    if 'slug' in data:
        cat.slug = data['slug']
    if 'description' in data:
        cat.description = data['description']
    if 'parent_id' in data:
        parent_id = int(data['parent_id']) if data['parent_id'] else None
        if parent_id == cat.id:
            return Response({'error': '不能选择自身作为父分类'}, status=400)
        if parent_id:
            try:
                cat.parent = Category.objects.get(id=parent_id)
            except Category.DoesNotExist:
                return Response({'error': '父分类不存在'}, status=400)
        else:
            cat.parent = None
    cat.save()
    return Response({'message': '分类已更新'})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def category_delete(request, pk):
    """删除分类"""
    try:
        cat = Category.objects.get(id=pk)
    except Category.DoesNotExist:
        return Response({'error': '分类不存在'}, status=404)
    child_count = Category.objects.filter(parent=cat).count()
    if child_count > 0:
        return Response({'error': f'该分类下有 {child_count} 个子分类，请先删除子分类'}, status=400)
    cat.delete()
    return Response({'message': '分类已删除'})


# === Tag ===

@api_view(['GET'])
@authentication_classes([])
@permission_classes([])
def tag_list(request):
    """标签列表"""
    qs = Tag.objects.all().order_by('name')
    data = [{'id': t.id, 'name': t.name, 'slug': t.slug} for t in qs]
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def tag_create(request):
    """创建标签"""
    name = request.data.get('name')
    if not name:
        return Response({'error': '标签名称不能为空'}, status=400)
    tag, created = Tag.objects.get_or_create(name=name)
    if not created:
        return Response({'error': '标签已存在'}, status=400)
    return Response({'message': '标签已创建', 'id': tag.id}, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def tag_delete(request, pk):
    """删除标签"""
    try:
        tag = Tag.objects.get(id=pk)
    except Tag.DoesNotExist:
        return Response({'error': '标签不存在'}, status=404)
    tag.delete()
    return Response({'message': '标签已删除'})


# === MediaFile ===

@api_view(['POST'])
def media_upload(request):
    """上传媒体文件（multipart：file/title/file_type）。

    OSS 插件已启用走对象存储（external_url），否则本地存储降级（/media/）。
    """
    from service_plugins.protocol import ServicePluginError
    from .storage_gateway import store_upload

    uploaded = request.FILES.get('file')
    if uploaded is None:
        return Response({'error': '未提供文件（file）'}, status=400)
    if uploaded.size == 0:
        return Response({'error': '文件内容为空'}, status=400)
    if uploaded.size > MAX_UPLOAD_SIZE:
        return Response({'error': '文件超过大小限制（10MB）'}, status=400)
    try:
        media = store_upload(
            getattr(request, 'tenant', None),
            uploaded,
            title=request.data.get('title', ''),
            file_type=request.data.get('file_type', ''),
            uploaded_by=request.user,
        )
    except ServicePluginError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(MediaFileSerializer(media, context={'request': request}).data, status=201)
