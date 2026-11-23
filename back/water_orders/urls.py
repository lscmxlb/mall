from rest_framework.routers import DefaultRouter

from .views import WaterOrderDetailViewSet

router = DefaultRouter()
router.register('details', WaterOrderDetailViewSet, basename='water-order-detail')

urlpatterns = router.urls