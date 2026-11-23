from rest_framework.routers import DefaultRouter

from .views import (
    CompanyBalanceViewSet,
    DepositCustodyViewSet,
    FundPoolViewSet,
    SplitAccountViewSet,
    SplitDailyReportViewSet,
    SplitOrderViewSet,
    SplitRecordViewSet,
    SplitRefundLogViewSet,
    SplitRuleItemViewSet,
    SplitRuleViewSet,
    SplitSettleLogViewSet,
    YsepayBankImportViewSet,
    YsepayBankReconcileMarkViewSet,
    YsepayBankStatementViewSet,
    YsepayDivLogViewSet,
    YsepayTradeViewSet,
)

router = DefaultRouter()
router.register('accounts', SplitAccountViewSet, basename='split-account')
router.register('fund-pools', FundPoolViewSet, basename='split-fund-pool')
router.register('rules', SplitRuleViewSet, basename='split-rule')
router.register('rule-items', SplitRuleItemViewSet, basename='split-rule-item')
router.register('orders', SplitOrderViewSet, basename='split-order')
router.register('records', SplitRecordViewSet, basename='split-record')
router.register('custodies', DepositCustodyViewSet, basename='split-custody')
router.register('refund-logs', SplitRefundLogViewSet, basename='split-refund-log')
router.register('settle-logs', SplitSettleLogViewSet, basename='split-settle-log')
router.register('balances', CompanyBalanceViewSet, basename='split-balance')
router.register('daily-reports', SplitDailyReportViewSet, basename='split-daily-report')
router.register('ysepay-trades', YsepayTradeViewSet, basename='ysepay-trade')
router.register('ysepay-div-logs', YsepayDivLogViewSet, basename='ysepay-div-log')
router.register('ysepay-bank-imports', YsepayBankImportViewSet, basename='ysepay-bank-import')
router.register('ysepay-bank-statements', YsepayBankStatementViewSet, basename='ysepay-bank-statement')
router.register('ysepay-reconcile-marks', YsepayBankReconcileMarkViewSet, basename='ysepay-reconcile-mark')

urlpatterns = router.urls