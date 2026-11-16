"""资产域 API（M4-3）：资产卡片/分组/领用/注册、折旧计提、处置。"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.exceptions import DocActionError, InvalidActionError
from roles.permissions import require_permission

from . import services
from .models import (
    Asset,
    AssetDelivery,
    AssetGroup,
    AssetRegistration,
    AssetRetirement,
    DepreciationRun,
)
from .serializers import (
    AssetDeliverySerializer,
    AssetDeliveryWriteSerializer,
    AssetGroupSerializer,
    AssetGroupWriteSerializer,
    AssetListSerializer,
    AssetRegistrationSerializer,
    AssetRegistrationWriteSerializer,
    AssetRetirementSerializer,
    AssetRetirementWriteSerializer,
    AssetSerializer,
    AssetWriteSerializer,
    DepreciationRunListSerializer,
    DepreciationRunSerializer,
    DepreciationRunWriteSerializer,
)

User = get_user_model()


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _user(pk):
    return User.objects.filter(pk=pk).first() if pk else None


def _group(pk):
    return AssetGroup.objects.filter(pk=pk).first() if pk else None


def _asset(pk):
    return Asset.objects.filter(pk=pk).first()


def _product(pk):
    if not pk:
        return None
    from products.models import Product

    return Product.objects.filter(pk=pk).first()


# ---------------------------------------------------------------------------
# 分组
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:group:view')
def group_list(request):
    qs = AssetGroup.objects.all()
    if request.GET.get('q'):
        q = request.GET['q']
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('code'), AssetGroupSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:group:manage')
def group_create(request):
    serializer = AssetGroupWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        group = services.create_group(
            code=data.get('code', ''), name=data.get('name', ''),
            method=data.get('method', AssetGroup.Method.STRAIGHT_LINE),
            useful_life_months=data.get('useful_life_months', 60),
            salvage_rate=data.get('salvage_rate', 0), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetGroupSerializer(group).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:group:view')
def group_detail(request, pk):
    group = AssetGroup.objects.filter(pk=pk).first()
    if group is None:
        return Response({'error': '分组不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AssetGroupSerializer(group).data)
    if request.method == 'DELETE':
        if not _has(request, 'asset:group:manage'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            services.delete_group(group)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    if not _has(request, 'asset:group:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AssetGroupWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        group = services.update_group(group, **serializer.validated_data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetGroupSerializer(group).data)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


# ---------------------------------------------------------------------------
# 资产
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:asset:view')
def asset_list(request):
    qs = Asset.objects.select_related('group')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('group_id'):
        qs = qs.filter(group_id=request.GET['group_id'])
    return _paginate(request, qs.order_by('-created_at'), AssetListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:asset:create')
def asset_create(request):
    serializer = AssetWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        asset = services.create_asset(
            name=data.get('name', ''), cost=data.get('cost', 0),
            group=_group(data.get('group_id')),
            product=_product(data.get('product_id')),
            method=data.get('method'),
            acquisition_date=data.get('acquisition_date'),
            in_service_date=data.get('in_service_date'),
            salvage_value=data.get('salvage_value'),
            useful_life_months=data.get('useful_life_months'),
            total_units=data.get('total_units', 0),
            note=data.get('note', ''), operator=request.user,
            activate=data.get('activate', False),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetSerializer(asset).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:asset:view')
def asset_detail(request, pk):
    asset = _asset(pk)
    if asset is None:
        return Response({'error': '资产不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        data = AssetSerializer(asset).data
        data['deliveries'] = AssetDeliverySerializer(
            asset.deliveries.select_related('employee').order_by('-id')[:20], many=True,
        ).data
        data['registrations'] = AssetRegistrationSerializer(
            asset.registrations.order_by('-id'), many=True,
        ).data
        data['retirements'] = AssetRetirementSerializer(
            asset.retirements.order_by('-id'), many=True,
        ).data
        return Response(data)
    if request.method == 'DELETE':
        if not _has(request, 'asset:asset:delete'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            services.delete_asset(asset)
        except ValueError as exc:
            return _action_error(exc)
        return Response({'ok': True})
    if not _has(request, 'asset:asset:update'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AssetWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = dict(serializer.validated_data)
    if 'group_id' in data:
        data['group'] = _group(data.pop('group_id'))
    if 'product_id' in data:
        from products.models import Product

        data['product'] = Product.objects.filter(pk=data.pop('product_id')).first()
    data.pop('activate', None)
    try:
        asset = services.update_asset(asset, **data)
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetSerializer(asset).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:asset:status')
def asset_activate(request, pk):
    asset = _asset(pk)
    if asset is None:
        return Response({'error': '资产不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        asset = services.activate_asset(asset)
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetSerializer(asset).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:delivery:manage')
def asset_deliver(request, pk):
    asset = _asset(pk)
    if asset is None:
        return Response({'error': '资产不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = AssetDeliveryWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        department = None
        if data.get('department_id'):
            from roles.models import Department

            department = Department.objects.filter(pk=data['department_id']).first()
        delivery = services.deliver_asset(
            asset, employee=_user(data.get('employee_id')),
            delivery_date=data.get('delivery_date'),
            expected_return_date=data.get('expected_return_date'),
            department=department, note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetDeliverySerializer(delivery).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:delivery:view')
def asset_registrations(request, pk):
    asset = _asset(pk)
    if asset is None:
        return Response({'error': '资产不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AssetRegistrationSerializer(
            asset.registrations.order_by('-id'), many=True).data)
    if not _has(request, 'asset:asset:update'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AssetRegistrationWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        row = services.add_registration(
            asset, registration_no=data['registration_no'],
            registration_date=data.get('registration_date'),
            expiry_date=data.get('expiry_date'), provider=data.get('provider', ''),
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetRegistrationSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:delivery:view')
def delivery_list(request):
    qs = AssetDelivery.objects.select_related('asset', 'employee')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('asset_id'):
        qs = qs.filter(asset_id=request.GET['asset_id'])
    return _paginate(request, qs.order_by('-id'), AssetDeliverySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:delivery:manage')
def delivery_return(request, pk):
    delivery = AssetDelivery.objects.filter(pk=pk).first()
    if delivery is None:
        return Response({'error': '领用单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        delivery = services.return_asset(delivery, returned_at=request.data.get('returned_at'))
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetDeliverySerializer(delivery).data)


# ---------------------------------------------------------------------------
# 折旧
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:view')
def depreciation_list(request):
    qs = DepreciationRun.objects.all()
    if request.GET.get('period'):
        qs = qs.filter(period=request.GET['period'])
    return _paginate(request, qs.order_by('-period'), DepreciationRunListSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:view')
def depreciation_preview(request):
    period = request.GET.get('period', '')
    try:
        data = services.preview_depreciation(period)
    except ValueError as exc:
        return _action_error(exc)
    return Response(data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:run')
def depreciation_create(request):
    serializer = DepreciationRunWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        run = services.create_depreciation_run(
            data['period'], doc_date=data.get('doc_date'),
            units_by_asset=data.get('units_by_asset'), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(DepreciationRunSerializer(run).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:run')
def depreciation_run_monthly(request):
    serializer = DepreciationRunWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        run = services.run_monthly_depreciation(
            data['period'], doc_date=data.get('doc_date'),
            units_by_asset=data.get('units_by_asset'), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(DepreciationRunSerializer(run).data)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:view')
def depreciation_detail(request, pk):
    run = DepreciationRun.objects.filter(pk=pk).first()
    if run is None:
        return Response({'error': '计提单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(DepreciationRunSerializer(run).data)
    if not _has(request, 'asset:depreciation:run'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    try:
        services.delete_depreciation_run(run)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:run')
def depreciation_complete(request, pk):
    run = DepreciationRun.objects.filter(pk=pk).first()
    if run is None:
        return Response({'error': '计提单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        run = services.complete_depreciation_run(run, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(DepreciationRunSerializer(run).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:depreciation:run')
def depreciation_void(request, pk):
    run = DepreciationRun.objects.filter(pk=pk).first()
    if run is None:
        return Response({'error': '计提单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        run = services.void_depreciation_run(run, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(DepreciationRunSerializer(run).data)


# ---------------------------------------------------------------------------
# 处置
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:retirement:view')
def retirement_list(request):
    qs = AssetRetirement.objects.select_related('asset')
    if request.GET.get('status'):
        qs = qs.filter(doc_status=request.GET['status'])
    return _paginate(request, qs.order_by('-id'), AssetRetirementSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:retirement:create')
def retirement_create(request):
    serializer = AssetRetirementWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    asset = _asset(data.get('asset_id'))
    if asset is None:
        return Response({'error': '资产不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        retirement = services.create_retirement(
            asset, proceeds=data.get('proceeds', 0), doc_date=data.get('doc_date'),
            reason=data.get('reason', ''), operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(AssetRetirementSerializer(retirement).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:retirement:view')
def retirement_detail(request, pk):
    retirement = AssetRetirement.objects.filter(pk=pk).first()
    if retirement is None:
        return Response({'error': '处置单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(AssetRetirementSerializer(retirement).data)
    if not _has(request, 'asset:retirement:create'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    try:
        services.delete_retirement(retirement)
    except ValueError as exc:
        return _action_error(exc)
    return Response({'ok': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:retirement:create')
def retirement_complete(request, pk):
    retirement = AssetRetirement.objects.filter(pk=pk).first()
    if retirement is None:
        return Response({'error': '处置单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        retirement = services.complete_retirement(retirement, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(AssetRetirementSerializer(retirement).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('asset:retirement:create')
def retirement_void(request, pk):
    retirement = AssetRetirement.objects.filter(pk=pk).first()
    if retirement is None:
        return Response({'error': '处置单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        retirement = services.void_retirement(retirement, operator=request.user)
    except (ValueError, DocActionError, InvalidActionError) as exc:
        return _action_error(exc)
    return Response(AssetRetirementSerializer(retirement).data)
