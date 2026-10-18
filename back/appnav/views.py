from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status

from roles.permissions import require_permission

from .models import AppTabbar, AppHomeNav, AppCenterNav
from .serializers import AppTabbarSerializer, AppHomeNavSerializer, AppCenterNavSerializer


# --- Public APIs ---
@api_view(['GET'])
@permission_classes([AllowAny])
def app_tabbar_list(request):
    items = AppTabbar.objects.filter(is_active=True)
    return Response({'count': items.count(), 'results': AppTabbarSerializer(items, many=True).data})


@api_view(['GET'])
@permission_classes([AllowAny])
def app_home_nav_list(request):
    items = AppHomeNav.objects.filter(is_active=True)
    return Response({'count': items.count(), 'results': AppHomeNavSerializer(items, many=True).data})


@api_view(['GET'])
@permission_classes([AllowAny])
def app_center_nav_list(request):
    items = AppCenterNav.objects.filter(is_active=True)
    return Response({'count': items.count(), 'results': AppCenterNavSerializer(items, many=True).data})


# --- Admin helpers ---
def _admin_list(Model, Serializer, request):
    items = Model.objects.all().order_by('sort_order', 'id')
    return Response({'count': items.count(), 'results': Serializer(items, many=True).data})


def _admin_create(request, Model, Serializer):
    serializer = Serializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


def _admin_update(request, pk, Model, Serializer):
    try:
        obj = Model.objects.get(pk=pk)
    except Model.DoesNotExist:
        return Response({'error': '导航项不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = Serializer(obj, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


def _admin_delete(request, pk, Model):
    try:
        obj = Model.objects.get(pk=pk)
    except Model.DoesNotExist:
        return Response({'error': '导航项不存在'}, status=status.HTTP_404_NOT_FOUND)
    obj.delete()
    return Response({'message': '删除成功'})


# --- Admin CRUD for AppTabbar ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:view')
def app_tabbar_admin_list(request):
    return _admin_list(AppTabbar, AppTabbarSerializer, request)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:create')
def app_tabbar_create(request):
    return _admin_create(request, AppTabbar, AppTabbarSerializer)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:update')
def app_tabbar_update(request, pk):
    return _admin_update(request, pk, AppTabbar, AppTabbarSerializer)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:delete')
def app_tabbar_delete(request, pk):
    return _admin_delete(request, pk, AppTabbar)


# --- Admin CRUD for AppHomeNav ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:view')
def app_home_nav_admin_list(request):
    return _admin_list(AppHomeNav, AppHomeNavSerializer, request)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:create')
def app_home_nav_create(request):
    return _admin_create(request, AppHomeNav, AppHomeNavSerializer)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:update')
def app_home_nav_update(request, pk):
    return _admin_update(request, pk, AppHomeNav, AppHomeNavSerializer)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:delete')
def app_home_nav_delete(request, pk):
    return _admin_delete(request, pk, AppHomeNav)


# --- Admin CRUD for AppCenterNav ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:view')
def app_center_nav_admin_list(request):
    return _admin_list(AppCenterNav, AppCenterNavSerializer, request)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:create')
def app_center_nav_create(request):
    return _admin_create(request, AppCenterNav, AppCenterNavSerializer)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:update')
def app_center_nav_update(request, pk):
    return _admin_update(request, pk, AppCenterNav, AppCenterNavSerializer)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('core:app_nav:delete')
def app_center_nav_delete(request, pk):
    return _admin_delete(request, pk, AppCenterNav)
