from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import Plugin
from .serializers import PluginSerializer, PluginInstallSerializer


@api_view(['GET'])
@permission_classes([AllowAny])
def plugin_list_public(request):
    plugins = Plugin.objects.filter(status='enabled')
    if t := request.GET.get('type'):
        plugins = plugins.filter(plugin_type=t)
    serializer = PluginSerializer(plugins, many=True)
    return Response({'count': plugins.count(), 'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_list(request):
    plugins = Plugin.objects.all()
    if t := request.GET.get('type'):
        plugins = plugins.filter(plugin_type=t)
    if s := request.GET.get('status'):
        plugins = plugins.filter(status=s)
    serializer = PluginSerializer(plugins, many=True)
    return Response({'count': plugins.count(), 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_create(request):
    serializer = PluginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_update(request, pk):
    try:
        plugin = Plugin.objects.get(pk=pk)
    except Plugin.DoesNotExist:
        return Response({'error': '插件不存在'}, status=404)
    serializer = PluginSerializer(plugin, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_delete(request, pk):
    try:
        plugin = Plugin.objects.get(pk=pk)
        plugin.delete()
        return Response({'message': '删除成功'})
    except Plugin.DoesNotExist:
        return Response({'error': '插件不存在'}, status=404)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_install(request, pk):
    try:
        plugin = Plugin.objects.get(pk=pk)
        plugin.status = 'installed'
        plugin.installed_at = timezone.now()
        if 'config' in request.data:
            plugin.config = request.data['config']
        plugin.save()
        return Response({'message': '安装成功'})
    except Plugin.DoesNotExist:
        return Response({'error': '插件不存在'}, status=404)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_enable(request, pk):
    try:
        plugin = Plugin.objects.get(pk=pk)
        if plugin.status not in ('installed', 'disabled'):
            return Response({'error': '请先安装插件'}, status=400)
        plugin.status = 'enabled'
        plugin.save()
        return Response({'message': '启用成功'})
    except Plugin.DoesNotExist:
        return Response({'error': '插件不存在'}, status=404)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def plugin_disable(request, pk):
    try:
        plugin = Plugin.objects.get(pk=pk)
        if plugin.status != 'enabled':
            return Response({'error': '插件未启用'}, status=400)
        plugin.status = 'disabled'
        plugin.save()
        return Response({'message': '禁用成功'})
    except Plugin.DoesNotExist:
        return Response({'error': '插件不存在'}, status=404)
