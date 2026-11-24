from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from core.query_filters import QueryFilterMixin
from regions.services import resolve_region

from . import services
from .models import (
    DeliveryFloorFee,
    DeliveryMan,
    DeliveryOrder,
    DeliveryOrderMan,
    LogisticsCompany,
    TicketVerify,
    Vehicle,
    VehicleBucketReturn,
    VehicleIncomeLog,
    VehicleInventory,
    VehicleLocation,
    VehicleRoutePoint,
)
from .serializers import (
    AddOrderManSerializer,
    AssignOrderSerializer,
    DeliverSerializer,
    DeliveryFloorFeeSerializer,
    DeliveryManSerializer,
    DeliveryOrderManSerializer,
    DeliveryOrderSerializer,
    FloorFeeCreateSerializer,
    FloorFeePaySerializer,
    LogisticsCompanySerializer,
    TicketVerifySerializer,
    VehicleBucketReturnSerializer,
    VehicleIncomeLogSerializer,
    VehicleInventoryAdjustSerializer,
    VehicleInventorySerializer,
    VehicleLocationSerializer,
    VehicleLocationWriteSerializer,
    VehicleReturnConfirmSerializer,
    VehicleReturnCreateSerializer,
    VehicleRoutePointSerializer,
    VehicleSerializer,
    VerifyOrderSerializer,
)


class StaffWriteMixin:
    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class OwnedReadMixin:
    owner_field = 'user'

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(**{self.owner_field: self.request.user})


def _delivery_man_of(user):
    return getattr(user, 'water_delivery_profile', None)


def _can_operate(user, order):
    if user.is_staff:
        return True
    man = _delivery_man_of(user)
    return bool(man and order.delivery_man_id == man.pk)


class LogisticsCompanyViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = LogisticsCompany.objects.select_related('store').all()
    serializer_class = LogisticsCompanySerializer
    filterset_fields = ['status', 'store']
    search_fields = ['company_name', 'contact_name', 'phone']


class DeliveryManViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = DeliveryMan.objects.select_related('user', 'store').all()
    serializer_class = DeliveryManSerializer
    filterset_fields = ['store', 'status']
    search_fields = ['name', 'phone', 'user__username']


class VehicleViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = Vehicle.objects.select_related('company', 'store', 'current_driver').all()
    serializer_class = VehicleSerializer
    filterset_fields = ['company', 'store', 'status']
    search_fields = ['plate_no', 'vehicle_name', 'company__company_name', 'current_driver__name']

    @action(detail=True, methods=['get'])
    def inventory(self, request, pk=None):
        vehicle = self.get_object()
        rows = vehicle.inventories.all()
        return Response(VehicleInventorySerializer(rows, many=True).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def adjust_inventory(self, request, pk=None):
        vehicle = self.get_object()
        serializer = VehicleInventoryAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            row = services.adjust_vehicle_inventory(vehicle, serializer.validated_data.pop('product_key'), **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(VehicleInventorySerializer(row).data)

    @action(detail=True, methods=['get'])
    def location(self, request, pk=None):
        vehicle = self.get_object()
        location = getattr(vehicle, 'location', None)
        if location is None:
            return Response({'detail': '暂无位置上报'}, status=status.HTTP_404_NOT_FOUND)
        return Response(VehicleLocationSerializer(location).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def report_location(self, request, pk=None):
        vehicle = self.get_object()
        serializer = VehicleLocationWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        driver = None
        driver_id = serializer.validated_data.pop('driver', None)
        if driver_id:
            driver = DeliveryMan.objects.filter(pk=driver_id).first()
        point = services.record_vehicle_location(vehicle, driver=driver, **serializer.validated_data)
        return Response(VehicleRoutePointSerializer(point).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'])
    def route(self, request, pk=None):
        vehicle = self.get_object()
        limit = min(int(request.GET.get('limit', 200)), 1000)
        points = vehicle.route_points.all()[:limit]
        return Response(VehicleRoutePointSerializer(points, many=True).data)


class DeliveryOrderViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = DeliveryOrder.objects.select_related(
        'user', 'order', 'store', 'region', 'delivery_man', 'vehicle', 'product',
        'verify_record',
    ).all()
    serializer_class = DeliveryOrderSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['status', 'store', 'delivery_man', 'vehicle', 'region', 'delivery_type', 'user']
    search_fields = [
        'order_sn', 'address_name', 'address_phone',
        'user__username', 'user__first_name', 'user__last_name',
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_staff:
            return qs
        man = _delivery_man_of(user)
        cond = Q(user=user)
        if man:
            cond |= Q(delivery_man=man)
        return qs.filter(cond)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user if not request.user.is_staff else data.get('user', request.user)
        region = data.get('region') or resolve_region(city=data.get('city'))
        pickup_code = services.generate_pickup_code() if data.get('delivery_type') == 1 else ''
        instance = serializer.save(
            user=user, region=region, order_sn=services.generate_order_sn(),
            pickup_code=pickup_code, status=0,
        )
        return Response(DeliveryOrderSerializer(instance).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def assign(self, request, pk=None):
        order = self.get_object()
        serializer = AssignOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        man = None
        vehicle = None
        if serializer.validated_data.get('delivery_man'):
            man = DeliveryMan.objects.filter(pk=serializer.validated_data['delivery_man']).first()
            if man is None:
                return Response({'error': '配送员不存在'}, status=status.HTTP_400_BAD_REQUEST)
        if serializer.validated_data.get('vehicle'):
            vehicle = Vehicle.objects.filter(pk=serializer.validated_data['vehicle']).first()
            if vehicle is None:
                return Response({'error': '车辆不存在'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            order = services.assign_order(
                order, delivery_man=man, vehicle=vehicle,
                source=serializer.validated_data.get('source', 0),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DeliveryOrderSerializer(order).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def add_man(self, request, pk=None):
        order = self.get_object()
        serializer = AddOrderManSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        man = DeliveryMan.objects.filter(pk=serializer.validated_data['delivery_man']).first()
        if man is None:
            return Response({'error': '配送员不存在'}, status=status.HTTP_400_BAD_REQUEST)
        assignment, created = services.add_order_man(
            order, man, is_leader=serializer.validated_data.get('is_leader', False),
        )
        return Response(
            DeliveryOrderManSerializer(assignment).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def accept(self, request, pk=None):
        order = self.get_object()
        man = _delivery_man_of(request.user)
        if not request.user.is_staff and man is None:
            return Response({'error': '仅配送员可接单'}, status=status.HTTP_403_FORBIDDEN)
        try:
            order = services.accept_order(order, delivery_man=man if not request.user.is_staff else None)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DeliveryOrderSerializer(order).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def start(self, request, pk=None):
        order = self.get_object()
        if not _can_operate(request.user, order):
            return Response({'error': '无权操作该配送单'}, status=status.HTTP_403_FORBIDDEN)
        try:
            order = services.start_delivery(order)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DeliveryOrderSerializer(order).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def deliver(self, request, pk=None):
        order = self.get_object()
        if not _can_operate(request.user, order):
            return Response({'error': '无权操作该配送单'}, status=status.HTTP_403_FORBIDDEN)
        serializer = DeliverSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = services.mark_delivered(order, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DeliveryOrderSerializer(order).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def verify(self, request, pk=None):
        order = self.get_object()
        if not _can_operate(request.user, order):
            return Response({'error': '无权核销该配送单'}, status=status.HTTP_403_FORBIDDEN)
        serializer = VerifyOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from water.models import TicketAccount
        account = TicketAccount.objects.filter(pk=serializer.validated_data['ticket_account']).first()
        if account is None:
            return Response({'error': '水票账户不存在'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            record, created = services.verify_order(
                order, operator=request.user, ticket_account=account,
                verify_buckets=serializer.validated_data.get('verify_buckets'),
                verify_type=serializer.validated_data.get('verify_type'),
                verify_code=serializer.validated_data.get('verify_code', ''),
                deposit_count=serializer.validated_data.get('deposit_count'),
                consume_vehicle_stock=serializer.validated_data.get('consume_vehicle_stock', False),
                bucket_nos=serializer.validated_data.get('bucket_nos'),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            TicketVerifySerializer(record).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if not request.user.is_staff and (order.user_id != request.user.pk or order.status != 0):
            return Response({'error': '只能取消自己尚未派单的配送单'}, status=status.HTTP_403_FORBIDDEN)
        try:
            order = services.cancel_order(order, remark=request.data.get('remark', ''))
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DeliveryOrderSerializer(order).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def floor_fee(self, request, pk=None):
        order = self.get_object()
        if not _can_operate(request.user, order):
            return Response({'error': '无权操作该配送单'}, status=status.HTTP_403_FORBIDDEN)
        serializer = FloorFeeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        man = _delivery_man_of(request.user)
        if request.user.is_staff and data.get('delivery_man'):
            man = DeliveryMan.objects.filter(pk=data['delivery_man']).first()
        try:
            fee, created = services.create_floor_fee(
                order, floor=data['floor'], has_elevator=data.get('has_elevator', False),
                unit_fee=data['unit_fee'], delivery_man=man,
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            DeliveryFloorFeeSerializer(fee).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my(self, request):
        qs = self.get_queryset().filter(user=request.user)
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(DeliveryOrderSerializer(page, many=True).data)
        return Response(DeliveryOrderSerializer(qs, many=True).data)


class DeliveryOrderManViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = DeliveryOrderMan.objects.select_related('order', 'delivery_man').all()
    serializer_class = DeliveryOrderManSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['order', 'delivery_man']


class TicketVerifyViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TicketVerify.objects.select_related('user', 'ticket_account', 'store', 'verify_by').all()
    serializer_class = TicketVerifySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['user', 'verify_type', 'store', 'delivery_order']
    search_fields = ['verify_code', 'user__username', 'user__first_name', 'user__last_name']


class DeliveryFloorFeeViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = DeliveryFloorFee.objects.select_related(
        'delivery', 'user', 'store', 'product', 'delivery_man',
    ).all()
    serializer_class = DeliveryFloorFeeSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['status', 'delivery', 'user', 'store']
    search_fields = ['delivery_order_sn', 'user__username', 'user__first_name', 'user__last_name']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def pay(self, request, pk=None):
        fee = self.get_object()
        serializer = FloorFeePaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            fee, created = services.pay_floor_fee(fee, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            DeliveryFloorFeeSerializer(fee).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class VehicleInventoryViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = VehicleInventory.objects.select_related('vehicle').all()
    serializer_class = VehicleInventorySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['vehicle', 'product_key']
    search_fields = ['product_name', 'vehicle__plate_no']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def adjust(self, request, pk=None):
        row = self.get_object()
        serializer = VehicleInventoryAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            row = services.adjust_vehicle_inventory(
                row.vehicle, data.get('product_key', row.product_key),
                stock_delta=data.get('stock_delta', 0),
                empty_delta=data.get('empty_delta', 0),
                product_name=data.get('product_name', ''),
                allow_negative=data.get('allow_negative', False),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(VehicleInventorySerializer(row).data)


class VehicleBucketReturnViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = VehicleBucketReturn.objects.select_related('vehicle', 'company', 'store').all()
    serializer_class = VehicleBucketReturnSerializer
    filterset_fields = ['vehicle', 'company', 'status']
    search_fields = ['vehicle__plate_no', 'company__company_name', 'remark']

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        if self.action == 'confirm':
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        vehicle_id = request.data.get('vehicle')
        vehicle = Vehicle.objects.filter(pk=vehicle_id).first()
        if vehicle is None:
            return Response({'error': '车辆不存在'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = VehicleReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record = services.submit_vehicle_bucket_return(vehicle, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(VehicleBucketReturnSerializer(record).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def confirm(self, request, pk=None):
        record = self.get_object()
        serializer = VehicleReturnConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record = services.confirm_vehicle_bucket_return(record, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(VehicleBucketReturnSerializer(record).data)


class VehicleIncomeLogViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = VehicleIncomeLog.objects.select_related('vehicle', 'company').all()
    serializer_class = VehicleIncomeLogSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['vehicle', 'company', 'income_type', 'income_date']
    ordering_fields = ['income_date', 'amount']


class VehicleLocationViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = VehicleLocation.objects.select_related('vehicle', 'driver').all()
    serializer_class = VehicleLocationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['vehicle', 'driver']