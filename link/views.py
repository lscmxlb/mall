from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from .models import Link
from .serializers import LinkSerializer


@api_view(['GET'])
@permission_classes([AllowAny])
def link_list_public(request):
    links = Link.objects.filter(is_active=True)
    return Response({'results': LinkSerializer(links, many=True).data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def link_admin_list(request):
    links = Link.objects.all()
    return Response({'count': links.count(), 'results': LinkSerializer(links, many=True).data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def link_admin_create(request):
    serializer = LinkSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def link_admin_update(request, pk):
    try:
        link = Link.objects.get(pk=pk)
    except Link.DoesNotExist:
        return Response({'error': '链接不存在'}, status=404)
    serializer = LinkSerializer(link, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def link_admin_delete(request, pk):
    try:
        Link.objects.get(pk=pk).delete()
        return Response({'message': '删除成功'})
    except Link.DoesNotExist:
        return Response({'error': '链接不存在'}, status=404)
