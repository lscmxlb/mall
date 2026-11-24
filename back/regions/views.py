from rest_framework import viewsets
from rest_framework.permissions import IsAdminUser, IsAuthenticated

from core.query_filters import QueryFilterMixin

from .models import Region, RegionProduct, RegionStore
from .serializers import RegionProductSerializer, RegionSerializer, RegionStoreSerializer


class StaffWriteMixin:
    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class RegionViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = Region.objects.select_related('default_store').all()
    serializer_class = RegionSerializer
    filterset_fields = ['status', 'is_default']
    search_fields = ['name', 'code']


class RegionStoreViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = RegionStore.objects.select_related('region', 'store').all()
    serializer_class = RegionStoreSerializer
    filterset_fields = ['region', 'store', 'status']
    pagination_class = None


class RegionProductViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = RegionProduct.objects.select_related('region', 'product').all()
    serializer_class = RegionProductSerializer
    filterset_fields = ['region', 'product', 'is_available']
    search_fields = ['product__title', 'region__name']
    pagination_class = None