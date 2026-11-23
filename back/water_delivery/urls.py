from rest_framework.routers import DefaultRouter

from .views import (
    DeliveryFloorFeeViewSet,
    DeliveryManViewSet,
    DeliveryOrderManViewSet,
    DeliveryOrderViewSet,
    LogisticsCompanyViewSet,
    TicketVerifyViewSet,
    VehicleBucketReturnViewSet,
    VehicleIncomeLogViewSet,
    VehicleInventoryViewSet,
    VehicleLocationViewSet,
    VehicleViewSet,
)

router = DefaultRouter()
router.register('logistics-companies', LogisticsCompanyViewSet, basename='water-logistics-company')
router.register('delivery-men', DeliveryManViewSet, basename='water-delivery-man')
router.register('orders', DeliveryOrderViewSet, basename='water-delivery-order')
router.register('order-men', DeliveryOrderManViewSet, basename='water-delivery-order-man')
router.register('ticket-verifies', TicketVerifyViewSet, basename='water-ticket-verify')
router.register('floor-fees', DeliveryFloorFeeViewSet, basename='water-floor-fee')
router.register('vehicles', VehicleViewSet, basename='water-vehicle')
router.register('vehicle-inventory', VehicleInventoryViewSet, basename='water-vehicle-inventory')
router.register('vehicle-returns', VehicleBucketReturnViewSet, basename='water-vehicle-return')
router.register('vehicle-incomes', VehicleIncomeLogViewSet, basename='water-vehicle-income')
router.register('vehicle-locations', VehicleLocationViewSet, basename='water-vehicle-location')

urlpatterns = router.urls