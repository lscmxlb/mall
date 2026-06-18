from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.contrib.auth.models import Permission
from .models import Role
from .serializers import RoleSerializer, RoleCreateSerializer

@api_view(['GET'])
def role_list(request):
    """
    获取角色列表
    """
    roles = Role.objects.all()
    serializer = RoleSerializer(roles, many=True)
    return Response(serializer.data)

@api_view(['POST'])
def role_create(request):
    """
    创建角色
    """
    serializer = RoleCreateSerializer(data=request.data)
    if serializer.is_valid():
        role = serializer.save()
        response_serializer = RoleSerializer(role)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def role_detail(request, pk):
    """
    获取单个角色详情
    """
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = RoleSerializer(role)
    return Response(serializer.data)

@api_view(['PUT', 'PATCH'])
def role_update(request, pk):
    """
    更新角色信息
    """
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = RoleCreateSerializer(role, data=request.data, partial=True)
    if serializer.is_valid():
        role = serializer.save()
        response_serializer = RoleSerializer(role)
        return Response(response_serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
def role_delete(request, pk):
    """
    删除角色
    """
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    # 检查是否有用户使用此角色
    if role.user_set.exists():
        return Response(
            {'error': '该角色已被用户使用，无法删除'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    role.delete()
    return Response({'message': '角色已删除'}, status=status.HTTP_204_NO_CONTENT)