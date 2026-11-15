from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from . import services
from .models import Department, Menu, Org, Role, RoleDept, RoleMenu, RoleOrg, UserRole
from .permissions import require_permission
from .serializers import (
    DepartmentSerializer,
    MenuSerializer,
    OrgSerializer,
    RoleMenuItemSerializer,
    RoleSerializer,
    RoleWriteSerializer,
)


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


# ---------------------------------------------------------------- 组织 / 部门 / 员工归属（M0）

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:org:view')
def org_list(request):
    """组织树（扁平下发，前端按 parent 组树）。"""
    orgs = Org.objects.select_related('parent').order_by('sort_order', 'id')
    data = OrgSerializer(orgs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:org:create')
def org_create(request):
    serializer = OrgSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:org:update')
def org_update(request, pk):
    try:
        org = Org.objects.get(pk=pk)
    except Org.DoesNotExist:
        return Response({'error': '组织不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = OrgSerializer(org, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:org:delete')
def org_delete(request, pk):
    try:
        org = Org.objects.get(pk=pk)
    except Org.DoesNotExist:
        return Response({'error': '组织不存在'}, status=status.HTTP_404_NOT_FOUND)
    if org.children.exists():
        return Response({'error': '该组织下还有子组织，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    if org.departments.exists():
        return Response({'error': '该组织下还有部门，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    if org.is_default:
        return Response({'error': '默认组织不可删除'}, status=status.HTTP_400_BAD_REQUEST)
    org.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:dept:view')
def dept_list(request):
    """部门列表（扁平下发；可按 org_id 过滤）。"""
    qs = Department.objects.select_related('org', 'parent').order_by('sort_order', 'id')
    org_id = request.GET.get('org_id')
    if org_id:
        qs = qs.filter(org_id=org_id)
    data = DepartmentSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:dept:create')
def dept_create(request):
    serializer = DepartmentSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:dept:update')
def dept_update(request, pk):
    try:
        dept = Department.objects.get(pk=pk)
    except Department.DoesNotExist:
        return Response({'error': '部门不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = DepartmentSerializer(dept, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:dept:delete')
def dept_delete(request, pk):
    try:
        dept = Department.objects.get(pk=pk)
    except Department.DoesNotExist:
        return Response({'error': '部门不存在'}, status=status.HTTP_404_NOT_FOUND)
    if dept.children.exists():
        return Response({'error': '该部门下还有子部门，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    if dept.admin_profiles.exists():
        return Response({'error': '仍有员工归属该部门，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    dept.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


def _replace_scope_grants(role, data):
    """角色授权组织/部门整体替换；返回错误信息或 None。"""
    for key, model, related in (
        ('org_ids', Org, role.role_orgs),
        ('dept_ids', Department, role.role_depts),
    ):
        if key not in data:
            continue
        ids = data.get(key) or []
        if not isinstance(ids, list):
            return f'{key} 必须为数组'
        known = set(model.objects.filter(id__in=ids).values_list('id', flat=True))
        unknown = [i for i in ids if i not in known]
        if unknown:
            return f'{key} 存在无效 id: {unknown}'
        related.all().delete()
        related.model.objects.bulk_create(
            [related.model(role=role, **{key[:-4]: model.objects.get(pk=i)}) for i in ids],
        )
    return None


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:role:update')
def role_scope_update(request, pk):
    """角色数据范围授权：data_scope + 授权组织/部门。"""
    try:
        role = Role.objects.get(pk=pk)
    except Role.DoesNotExist:
        return Response({'error': '角色不存在'}, status=status.HTTP_404_NOT_FOUND)
    with transaction.atomic():
        if 'data_scope' in request.data:
            serializer = RoleWriteSerializer(role, data={'data_scope': request.data['data_scope']}, partial=True)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            serializer.save()
        error = _replace_scope_grants(role, request.data)
        if error:
            transaction.set_rollback(True)
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RoleSerializer(role).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:staff:view')
def staff_list(request):
    """员工（可授予角色/归属组织部门的后台账号）列表。"""
    User = get_user_model()
    qs = (
        User.objects.filter(Q(is_staff=True) | Q(role_links__isnull=False))
        .select_related('admin_profile', 'admin_profile__org', 'admin_profile__department')
        .distinct()
        .order_by('id')
    )
    keyword = request.GET.get('q', '').strip()
    if keyword:
        qs = qs.filter(Q(username__icontains=keyword) | Q(name__icontains=keyword))
    data = []
    for user in qs:
        profile = getattr(user, 'admin_profile', None)
        data.append({
            'id': user.pk,
            'username': user.get_username(),
            'name': getattr(user, 'name', '') or '',
            'is_active': user.is_active,
            'is_superuser': user.is_superuser,
            'roles': [link.role.role_code for link in user.role_links.select_related('role')],
            'org_id': getattr(profile, 'org_id', None),
            'org_name': profile.org.name if profile and profile.org_id else '',
            'department_id': getattr(profile, 'department_id', None),
            'department_name': profile.department.name if profile and profile.department_id else '',
        })
    return Response({'results': data, 'count': len(data)})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('settings:staff:update')
def staff_scope_update(request, user_id):
    """员工归属：所属组织 + 所属部门。"""
    from users.models import AdminProfile

    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)

    org_id = request.data.get('org_id')
    department_id = request.data.get('department_id')
    if org_id and not Org.objects.filter(pk=org_id).exists():
        return Response({'error': '组织不存在'}, status=status.HTTP_400_BAD_REQUEST)
    if department_id and not Department.objects.filter(pk=department_id).exists():
        return Response({'error': '部门不存在'}, status=status.HTTP_400_BAD_REQUEST)

    profile, _ = AdminProfile.objects.get_or_create(user=user)
    profile.org_id = org_id or None
    profile.department_id = department_id or None
    profile.save(update_fields=['org', 'department', 'updated_at'])
    return Response({
        'user_id': user.pk,
        'org_id': profile.org_id,
        'department_id': profile.department_id,
    })
