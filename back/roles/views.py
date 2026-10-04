from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from . import services
from .models import Menu, Role, RoleMenu, UserRole
from .permissions import require_permission
from .serializers import MenuSerializer, RoleMenuItemSerializer, RoleSerializer, RoleWriteSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:view')
def role_list(request):
    roles = Role.objects.prefetch_related('user_links').all()
    data = RoleSerializer(roles, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:create')
def role_create(request):
    serializer = RoleWriteSerializer(data=request.data)
    if serializer.is_valid():
        role = serializer.save()
        return Response(RoleSerializer(role).data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:view')
def role_detail(request, pk):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(RoleSerializer(role).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:update')
def role_update(request, pk):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RoleWriteSerializer(role, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(RoleSerializer(role).data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:delete')
def role_delete(request, pk):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    if role.user_links.exists():
        return Response({'error': '该角色已分配给用户，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    role.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:view')
def role_menus(request, pk):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    items = [
        {'menu_id': link.menu_id, 'actions': link.actions}
        for link in role.role_menus.all()
    ]
    return Response({'role_id': role.pk, 'items': items, 'count': len(items)})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:update')
def role_menus_update(request, pk):
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RoleMenuItemSerializer(data=request.data.get('items', []), many=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    items = serializer.validated_data
    menu_ids = [item['menu_id'] for item in items]
    known_ids = set(Menu.objects.filter(id__in=menu_ids).values_list('id', flat=True))
    unknown = [menu_id for menu_id in menu_ids if menu_id not in known_ids]
    if unknown:
        return Response({'error': f'菜单不存在: {unknown}'}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        role.role_menus.all().delete()
        for item in items:
            RoleMenu.objects.create(role=role, menu_id=item['menu_id'], actions=item['actions'])
    return Response({'role_id': role.pk, 'items': items, 'count': len(items)})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:menu:view')
def menu_list(request):
    menus = Menu.objects.all()
    data = MenuSerializer(menus, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def menu_tree_mine(request):
    """当前登录用户的菜单树（D13）——无需额外权限，任何登录用户都可读取自己的菜单"""
    if not request.user.is_authenticated:
        return Response({'detail': '需要身份认证'}, status=status.HTTP_401_UNAUTHORIZED)
    tenant = getattr(request, 'tenant', None)
    return Response({
        'results': services.user_menu_tree(request.user, tenant),
        'permission_keys': sorted(services.user_permission_keys(request.user)),
        'data_scope': services.user_data_scope(request.user),
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:view')
def user_roles(request, user_id):
    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
    role_ids = list(UserRole.objects.filter(user=user).values_list('role_id', flat=True))
    return Response({'user_id': user.pk, 'username': user.get_username(), 'role_ids': role_ids})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:update')
def user_roles_update(request, user_id):
    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
    role_ids = request.data.get('role_ids')
    if not isinstance(role_ids, list):
        return Response({'error': 'role_ids 必须为数组'}, status=status.HTTP_400_BAD_REQUEST)
    known_ids = set(Role.objects.filter(id__in=role_ids).values_list('id', flat=True))
    unknown = [role_id for role_id in role_ids if role_id not in known_ids]
    if unknown:
        return Response({'error': f'角色不存在: {unknown}'}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        UserRole.objects.filter(user=user).delete()
        for role_id in role_ids:
            UserRole.objects.create(user=user, role_id=role_id)
    return Response({'user_id': user.pk, 'role_ids': role_ids})
