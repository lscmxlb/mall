from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from .models import File
from .serializers import FileSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def file_list(request):
    files = File.objects.all()
    if t := request.GET.get('storage_type'):
        files = files.filter(storage_type=t)
    serializer = FileSerializer(files, many=True)
    return Response({'count': files.count(), 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def file_create(request):
    serializer = FileSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def file_delete(request, pk):
    try:
        f = File.objects.get(pk=pk)
        f.delete()
        return Response({'message': '删除成功'})
    except File.DoesNotExist:
        return Response({'error': '文件不存在'}, status=404)
