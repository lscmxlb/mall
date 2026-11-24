"""账号 CRUD API（读写 AUTH_USER_MODEL 上的真实账号）。

历史缺陷（2026-11-16 dev 实测）：本模块原先读写 `users.User`（`users_user` 表）。
项目登录、订单、角色、AdminProfile 全部挂在 `settings.AUTH_USER_MODEL`（`auth_user`）上，
`users_user` 是恒为空的遗留表，于是：
  1. 后台「用户管理」列表永远为空（前端拿不到任何账号）；
  2. 通过 `/api/users/create/` 注册的账号进不了登录体系（注册即登录会失败）；
  3. 这些端点原先无任何权限校验，任何登录用户都能列出/删除「用户」——只因表为空才没被利用。
现统一到真实账号模型，并把管理口径收口（管理员可管全部，本人只能读写自己）。
"""
from django.contrib.auth import get_user_model, login
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .serializers import AccountSerializer

User = get_user_model()


def _is_manager(request):
    return bool(request.user and (request.user.is_superuser or request.user.is_staff))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_list(request):
    """用户列表：管理员见全量，普通用户只看得见自己。"""
    users = User.objects.select_related('admin_profile', 'customer_profile__customer_group').order_by('id')
    if not _is_manager(request):
        users = users.filter(pk=request.user.pk)
    return Response(AccountSerializer(users, many=True).data)


@api_view(['POST'])
@permission_classes([AllowAny])
def user_create(request):
    """创建用户（注册）— 开放给未登录用户；落在真实账号模型上，注册后立即可登录。"""
    serializer = AccountSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    user = serializer.save()
    # 注册不允许自封管理员
    if user.is_staff or user.is_superuser:
        user.is_staff = False
        user.is_superuser = False
        user.save(update_fields=['is_staff', 'is_superuser'])
    # 注册成功后自动登录（创建 Session）
    login(request, user)
    request.session.set_expiry(3600)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_detail(request, pk):
    """单个用户详情（管理员或本人）。"""
    try:
        user = User.objects.select_related('admin_profile', 'customer_profile__customer_group').get(pk=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
    if not (_is_manager(request) or user.pk == request.user.pk):
        return Response({'detail': '无权查看该用户'}, status=status.HTTP_403_FORBIDDEN)
    return Response(AccountSerializer(user).data)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def user_update(request, pk):
    """更新用户信息（管理员或本人；非管理员不得提权）。"""
    try:
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
    if not (_is_manager(request) or user.pk == request.user.pk):
        return Response({'detail': '无权修改该用户'}, status=status.HTTP_403_FORBIDDEN)

    data = dict(request.data) if hasattr(request.data, 'items') else request.data
    if not _is_manager(request):
        for field in ('is_staff', 'is_superuser', 'password'):
            data.pop(field, None)
    serializer = AccountSerializer(user, data=data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def user_delete(request, pk):
    """删除用户（仅管理员，且不能删除当前登录账号）。"""
    if not _is_manager(request):
        return Response({'detail': '仅管理员可删除用户'}, status=status.HTTP_403_FORBIDDEN)
    try:
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
    if user.pk == request.user.pk:
        return Response({'detail': '不能删除当前登录账号'}, status=status.HTTP_400_BAD_REQUEST)

    user.delete()
    return Response({'message': '用户已删除'}, status=status.HTTP_204_NO_CONTENT)
