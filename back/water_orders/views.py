from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from orders.models import Order

from . import services
from .models import WaterOrderDetail
from .serializers import WaterOrderDetailSerializer, WaterOrderDetailWriteSerializer


class WaterOrderDetailViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet,
):
    serializer_class = WaterOrderDetailSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('order', 'store', 'delivery_type', 'product')

    def get_queryset(self):
        qs = WaterOrderDetail.objects.select_related(
            'order', 'store', 'product', 'stored_card_face', 'delivery_order',
        )
        if self.request.user.is_staff:
            return qs
        return qs.filter(order__user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = WaterOrderDetailWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = Order.objects.filter(pk=data.pop('order')).first()
        if order is None:
            return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
        if not request.user.is_staff and order.user_id != request.user.pk:
            return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
        try:
            detail, created = services.prepare_water_order(order, actor=request.user, **data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        body = self.get_serializer(detail).data
        body['created'] = created
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def sync(self, request, pk=None):
        detail = self.get_object()
        if detail.order.status not in ('confirmed', 'shipped', 'delivered'):
            return Response({'detail': '仅已支付订单可同步'}, status=status.HTTP_400_BAD_REQUEST)
        services.handle_order_paid(detail.order)
        detail.refresh_from_db()
        return Response(self.get_serializer(detail).data)