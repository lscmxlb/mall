from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import Config


@api_view(['GET'])
def config_public_list(request):
    """公开配置列表"""
    qs = Config.objects.filter(is_public=True)
    data = {}
    for c in qs:
        data[c.key] = c.value
    return Response(data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def config_list(request):
    """配置列表（管理员）"""
    qs = Config.objects.all()
    group = request.GET.get('group')
    if group:
        qs = qs.filter(group=group)
    data = []
    for c in qs:
        data.append({
            'id': c.id,
            'key': c.key,
            'group': c.group,
            'group_display': c.get_group_display(),
            'value': c.value,
            'value_type': c.value_type,
            'description': c.description,
            'is_public': c.is_public,
        })
    return Response({'results': data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def config_create(request):
    """创建配置"""
    data = request.data
    if not all(k in data for k in ('key', 'value')):
        return Response({'error': '缺少必填字段'}, status=400)
    c, created = Config.objects.get_or_create(
        key=data['key'],
        defaults={
            'value': data['value'],
            'group': data.get('group', 'other'),
            'value_type': data.get('value_type', 'string'),
            'description': data.get('description', ''),
            'is_public': data.get('is_public', False),
        }
    )
    if not created:
        return Response({'error': '配置键已存在'}, status=400)
    return Response({'message': '配置已创建', 'id': c.id}, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def config_update(request, pk):
    """更新配置"""
    try:
        c = Config.objects.get(id=pk)
    except Config.DoesNotExist:
        return Response({'error': '配置不存在'}, status=404)
    for field in ('value', 'group', 'value_type', 'description', 'is_public'):
        if field in request.data:
            setattr(c, field, request.data[field])
    c.save()
    return Response({'message': '配置已更新'})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def config_delete(request, pk):
    """删除配置"""
    try:
        c = Config.objects.get(id=pk)
    except Config.DoesNotExist:
        return Response({'error': '配置不存在'}, status=404)
    c.delete()
    return Response({'message': '配置已删除'})
