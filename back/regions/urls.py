from rest_framework.routers import DefaultRouter

from .views import RegionProductViewSet, RegionStoreViewSet, RegionViewSet

router = DefaultRouter()
router.register('stores', RegionStoreViewSet, basename='region-store')
router.register('products', RegionProductViewSet, basename='region-product')
router.register('', RegionViewSet, basename='region')

urlpatterns = router.urls