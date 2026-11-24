from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BrokerageDebtViewSet,
    BrokerageFrozenViewSet,
    BrokerageLogViewSet,
    BrokerageRuleViewSet,
    GroupLeaderApplyViewSet,
    LeaderApplyViewSet,
    SalesmanAccountViewSet,
    SalesmanCustomerViewSet,
    SalesmanSettingViewSet,
    SpreadApplyViewSet,
    SpreadRelationViewSet,
    TeamPerformanceView,
    WithdrawalViewSet,
)

router = DefaultRouter()
router.register('rules', BrokerageRuleViewSet, basename='brokerage-rule')
router.register('relations', SpreadRelationViewSet, basename='spread-relation')
router.register('logs', BrokerageLogViewSet, basename='brokerage-log')
router.register('frozen', BrokerageFrozenViewSet, basename='brokerage-frozen')
router.register('debts', BrokerageDebtViewSet, basename='brokerage-debt')
router.register('salesman-settings', SalesmanSettingViewSet, basename='salesman-setting')
router.register('salesman-customers', SalesmanCustomerViewSet, basename='salesman-customer')
router.register('salesman-accounts', SalesmanAccountViewSet, basename='salesman-account')
router.register('spread-applies', SpreadApplyViewSet, basename='spread-apply')
router.register('leader-applies', LeaderApplyViewSet, basename='leader-apply')
router.register('group-leader-applies', GroupLeaderApplyViewSet, basename='group-leader-apply')
router.register('withdrawals', WithdrawalViewSet, basename='withdrawal')

urlpatterns = router.urls + [
    path('team-performance/', TeamPerformanceView.as_view(), name='team-performance'),
]
