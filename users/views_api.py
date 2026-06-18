from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.contrib.auth.models import User as AuthUser
from django.shortcuts import get_object_or_404
from .models import User
from .serializers import UserSerializer, UserCreateSerializer
from .permissions import check_user_permission

@api_view(['GET'])
def user_list(request):
    """
    获取用户列表 - 需要认证和查看权限
    """
    try:
        # 检查权限
        if not check_user_permission(request.user, 'can_view_user'):
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        users = User.objects.all()
        serializer = UserSerializer(users, many=True)
        return Response(serializer.data)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([AllowAny])
def user_create(request):
    """
    创建用户 - 管理员需要认证和权限，匿名用户可直接注册
    """
    try:
        # Anonymous users can self-register without permission check
        if request.user.is_authenticated:
            if not check_user_permission(request.user, 'can_add_user'):
                return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)

        serializer = UserCreateSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            response_serializer = UserSerializer(user)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def user_detail(request, pk):
    """
    获取单个用户详情 - 需要认证和查看权限
    """
    try:
        # 检查权限
        if not check_user_permission(request.user, 'can_view_user'):
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        user = get_object_or_404(User, pk=pk)
        serializer = UserSerializer(user)
        return Response(serializer.data)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['PUT', 'PATCH'])
def user_update(request, pk):
    """
    更新用户信息 - 需要认证和修改权限
    """
    try:
        # 检查权限
        if not check_user_permission(request.user, 'can_change_user'):
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        user = get_object_or_404(User, pk=pk)
        serializer = UserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['DELETE'])
def user_delete(request, pk):
    """
    删除用户 - 需要认证和删除权限
    """
    try:
        # 检查权限
        if not check_user_permission(request.user, 'can_delete_user'):
            return Response({'error': '权限不足'}, status=status.HTTP_403_FORBIDDEN)
            
        user = get_object_or_404(User, pk=pk)
        user.delete()
        return Response({'message': '用户已删除'}, status=status.HTTP_204_NO_CONTENT)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)