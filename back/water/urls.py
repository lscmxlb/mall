from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BucketCreditViewSet,
    BucketDebtViewSet,
    BucketDepositViewSet,
    BucketInstanceViewSet,
    BucketLeaseBillingViewSet,
    BucketLeaseCompanyViewSet,
    BucketLeaseContractViewSet,
    DepositLogViewSet,
    MyWaterSummaryView,
    TicketAccountViewSet,
    TicketLogViewSet,
    WaterProductConfigViewSet,
)

router = DefaultRouter()
router.register('product-configs', WaterProductConfigViewSet, basename='water-product-config')
router.register('ticket-accounts', TicketAccountViewSet, basename='water-ticket-account')
router.register('ticket-logs', TicketLogViewSet, basename='water-ticket-log')
router.register('deposits', BucketDepositViewSet, basename='water-deposit')
router.register('deposit-logs', DepositLogViewSet, basename='water-deposit-log')
router.register('credits', BucketCreditViewSet, basename='water-credit')
router.register('debts', BucketDebtViewSet, basename='water-debt')
router.register('lease-companies', BucketLeaseCompanyViewSet, basename='water-lease-company')
router.register('lease-contracts', BucketLeaseContractViewSet, basename='water-lease-contract')
router.register('buckets', BucketInstanceViewSet, basename='water-bucket')
router.register('lease-billings', BucketLeaseBillingViewSet, basename='water-lease-billing')

urlpatterns = [
    path('my/summary/', MyWaterSummaryView.as_view(), name='water-my-summary'),
] + router.urls