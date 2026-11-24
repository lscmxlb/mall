from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdExchangeRecordViewSet,
    AdExchangeRuleViewSet,
    AdExchangeView,
    BucketCreditViewSet,
    BucketDebtViewSet,
    BucketDepositViewSet,
    BucketInstanceViewSet,
    BucketLeaseBillingViewSet,
    BucketLeaseCompanyViewSet,
    BucketLeaseContractViewSet,
    CustomerGroupViewSet,
    DepositLogViewSet,
    EnterpriseCustomerViewSet,
    MyWaterSummaryView,
    ProductScopeView,
    RedemptionLookupView,
    RedemptionRedeemView,
    TicketAccountViewSet,
    TicketLogViewSet,
    WaterCustomerViewSet,
    WaterProductConfigViewSet,
    WaterReconcileView,
    WaterReportView,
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
router.register('customers', WaterCustomerViewSet, basename='water-customer')
router.register('customer-groups', CustomerGroupViewSet, basename='water-customer-group')
router.register('enterprise-customers', EnterpriseCustomerViewSet, basename='water-enterprise-customer')
router.register('ad-exchange-rules', AdExchangeRuleViewSet, basename='water-ad-exchange-rule')
router.register('ad-exchange-records', AdExchangeRecordViewSet, basename='water-ad-exchange-record')

urlpatterns = [
    path('my/summary/', MyWaterSummaryView.as_view(), name='water-my-summary'),
    path('redemption/lookup/', RedemptionLookupView.as_view(), name='water-redemption-lookup'),
    path('redemption/redeem/', RedemptionRedeemView.as_view(), name='water-redemption-redeem'),
    path('reports/overview/', WaterReportView.as_view(), name='water-report-overview'),
    path('reconcile/', WaterReconcileView.as_view(), name='water-reconcile'),
    path('ad-exchange/', AdExchangeView.as_view(), name='water-ad-exchange'),
    path('product-scope/', ProductScopeView.as_view(), name='water-product-scope'),
] + router.urls