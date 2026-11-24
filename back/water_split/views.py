from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from core.query_filters import QueryFilterMixin

from orders.models import Order
from regions.models import Region

from . import services
from .models import (
    CompanyBalance,
    DepositCustody,
    FundPool,
    SplitAccount,
    SplitDailyReport,
    SplitOrder,
    SplitRecord,
    SplitRefundLog,
    SplitSettleLog,
    SplitRule,
    SplitRuleItem,
    YsepayBankImport,
    YsepayBankReconcileMark,
    YsepayBankStatement,
    YsepayDivLog,
    YsepayTrade,
)
from .serializers import (
    BankImportSerializer,
    CompanyBalanceSerializer,
    DailyReportGenerateSerializer,
    DepositCustodyCreateSerializer,
    DepositCustodyRefundSerializer,
    DepositCustodySerializer,
    DivRegisterSerializer,
    DivResultSerializer,
    FundPoolSerializer,
    SplitAccountSerializer,
    SplitDailyReportSerializer,
    SplitOrderCreateSerializer,
    SplitOrderSerializer,
    SplitRecordSerializer,
    SplitRefundLogSerializer,
    SplitRefundSerializer,
    SplitRuleItemSerializer,
    SplitRuleSerializer,
    SplitSettleLogSerializer,
    SplitSettleSerializer,
    YsepayBankImportSerializer,
    YsepayBankReconcileMarkSerializer,
    YsepayBankStatementSerializer,
    YsepayConfirmSerializer,
    YsepayDeliverSerializer,
    YsepayDivLogSerializer,
    YsepayTradePaidSerializer,
    YsepayTradeRegisterSerializer,
    YsepayTradeSerializer,
)

User = get_user_model()


class SplitAccountViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SplitAccount.objects.all()
    serializer_class = SplitAccountSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['account_type', 'status', 'ysepay_onboard_status']
    search_fields = ['account_name', 'contact_name', 'phone', 'ysepay_merc_id']


class FundPoolViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = FundPool.objects.all()
    serializer_class = FundPoolSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['pool_type', 'status']


class SplitRuleViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SplitRule.objects.select_related('product', 'region').prefetch_related('items__account').all()
    serializer_class = SplitRuleSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['product', 'region', 'status']


class SplitRuleItemViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SplitRuleItem.objects.select_related('rule', 'account').all()
    serializer_class = SplitRuleItemSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['rule', 'account', 'fund_pool_code', 'is_custody', 'is_subsidy']


class SplitOrderViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SplitOrder.objects.select_related('order', 'region', 'rule').prefetch_related('records__account').all()
    serializer_class = SplitOrderSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status', 'region', 'region_key', 'rule', 'legacy_order_id']
    search_fields = ['order__order_number']

    def create(self, request, *args, **kwargs):
        serializer = SplitOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = None
        if data.get('order'):
            order = Order.objects.filter(pk=data['order']).first()
            if order is None:
                return Response({'error': '订单不存在'}, status=status.HTTP_400_BAD_REQUEST)
        rule = None
        if data.get('rule'):
            rule = SplitRule.objects.filter(pk=data['rule']).first()
            if rule is None:
                return Response({'error': '分账规则不存在'}, status=status.HTTP_400_BAD_REQUEST)
        region = None
        if data.get('region'):
            region = Region.objects.filter(pk=data['region']).first()
            if region is None:
                return Response({'error': '地区不存在'}, status=status.HTTP_400_BAD_REQUEST)
        split_order, created = services.create_split_order(
            order=order, legacy_order_id=data.get('legacy_order_id', 0),
            total_amount=data.get('total_amount', 0), pool_amounts=data.get('pool_amounts', {}),
            rule=rule, region=region, order_sn=data.get('order_sn', ''),
            remark=data.get('remark', ''),
        )
        return Response(
            SplitOrderSerializer(split_order).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def settle(self, request, pk=None):
        split_order = self.get_object()
        serializer = SplitSettleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            logs, created = services.settle_split_order(split_order, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {'logs': SplitSettleLogSerializer(logs, many=True).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def refund(self, request, pk=None):
        split_order = self.get_object()
        serializer = SplitRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            log, created = services.refund_split_order(split_order, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            SplitRefundLogSerializer(log).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def register_div(self, request, pk=None):
        split_order = self.get_object()
        data = request.data.copy()
        data['split_order'] = split_order.pk
        serializer = DivRegisterSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
        validated.pop('split_order', None)
        div, created = services.register_div_log(split_order, **validated)
        return Response(
            YsepayDivLogSerializer(div).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SplitRecordViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SplitRecord.objects.select_related('split_order', 'account').all()
    serializer_class = SplitRecordSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['split_order', 'account', 'fund_pool_code', 'settle_status', 'is_custody']


class DepositCustodyViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = DepositCustody.objects.select_related('account', 'user', 'order').all()
    serializer_class = DepositCustodySerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['account', 'user', 'order', 'status']
    http_method_names = ['get', 'post', 'head', 'options']

    def create(self, request, *args, **kwargs):
        serializer = DepositCustodyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        account = SplitAccount.objects.filter(pk=data['account']).first()
        user = User.objects.filter(pk=data['user']).first()
        if account is None or user is None:
            return Response({'error': '分账方或用户不存在'}, status=status.HTTP_400_BAD_REQUEST)
        order = None
        if data.get('order'):
            order = Order.objects.filter(pk=data['order']).first()
            if order is None:
                return Response({'error': '订单不存在'}, status=status.HTTP_400_BAD_REQUEST)
        custody, created = services.record_deposit_custody(
            account=account, user=user, order=order,
            legacy_order_id=data.get('legacy_order_id', 0),
            deposit_count=data.get('deposit_count', 0),
            deposit_amount=data.get('deposit_amount', 0),
            rent_amount=data.get('rent_amount', 0),
            rent_fee=data.get('rent_fee', 0),
        )
        return Response(
            DepositCustodySerializer(custody).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def refund(self, request, pk=None):
        custody = self.get_object()
        serializer = DepositCustodyRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            custody, created = services.refund_deposit_custody(custody, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            DepositCustodySerializer(custody).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SplitRefundLogViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SplitRefundLog.objects.select_related('split_order', 'order').all()
    serializer_class = SplitRefundLogSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['split_order', 'legacy_order_id', 'is_full']


class SplitSettleLogViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SplitSettleLog.objects.select_related('account').all()
    serializer_class = SplitSettleLogSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['account', 'status']


class CompanyBalanceViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = CompanyBalance.objects.select_related('account').all()
    serializer_class = CompanyBalanceSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['account']


class SplitDailyReportViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SplitDailyReport.objects.select_related('region').all()
    serializer_class = SplitDailyReportSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['report_date', 'region_key', 'status']

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def generate(self, request):
        serializer = DailyReportGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        region = None
        if serializer.validated_data.get('region'):
            region = Region.objects.filter(pk=serializer.validated_data['region']).first()
            if region is None:
                return Response({'error': '地区不存在'}, status=status.HTTP_400_BAD_REQUEST)
        reports = services.build_daily_report(
            serializer.validated_data.get('day'), region=region,
        )
        return Response(SplitDailyReportSerializer(reports, many=True).data, status=status.HTTP_201_CREATED)


class YsepayTradeViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = YsepayTrade.objects.select_related('order').all()
    serializer_class = YsepayTradeSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status', 'order', 'order_id_text', 'payee_merc_id']
    search_fields = ['out_order_id', 'trade_sn', 'order_id_text']

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def register(self, request):
        serializer = YsepayTradeRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = None
        if data.get('order'):
            order = Order.objects.filter(pk=data['order']).first()
            if order is None:
                return Response({'error': '订单不存在'}, status=status.HTTP_400_BAD_REQUEST)
        data.pop('order', None)
        trade, created = services.register_ysepay_trade(order=order, **data)
        return Response(
            YsepayTradeSerializer(trade).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def deliver(self, request, pk=None):
        trade = self.get_object()
        serializer = YsepayDeliverSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            trade = services.mark_trade_delivered(trade, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(YsepayTradeSerializer(trade).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def confirm(self, request, pk=None):
        trade = self.get_object()
        serializer = YsepayConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            trade = services.mark_trade_confirmed(trade, **serializer.validated_data)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(YsepayTradeSerializer(trade).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def paid(self, request, pk=None):
        trade = self.get_object()
        serializer = YsepayTradePaidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        trade, created = services.mark_ysepay_trade_paid(trade, **serializer.validated_data)
        return Response(
            YsepayTradeSerializer(trade).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class YsepayDivLogViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = YsepayDivLog.objects.select_related('order').all()
    serializer_class = YsepayDivLogSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status', 'order', 'order_id_text', 'payee_merc_id']
    search_fields = ['out_order_id']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def result(self, request, pk=None):
        div = self.get_object()
        serializer = DivResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        div = services.mark_div_result(div, **serializer.validated_data)
        return Response(YsepayDivLogSerializer(div).data)


class YsepayBankImportViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = YsepayBankImport.objects.all()
    serializer_class = YsepayBankImportSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['merc_id', 'period', 'status']

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def import_rows(self, request):
        serializer = BankImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch, statements = services.import_bank_statements(**serializer.validated_data)
        return Response(
            {
                'batch': YsepayBankImportSerializer(batch).data,
                'statement_count': len(statements),
            },
            status=status.HTTP_201_CREATED,
        )


class YsepayBankStatementViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = YsepayBankStatement.objects.select_related('import_batch').all()
    serializer_class = YsepayBankStatementSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['import_batch', 'merc_id', 'trade_date', 'direction', 'serial_no']


class YsepayBankReconcileMarkViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = YsepayBankReconcileMark.objects.all()
    serializer_class = YsepayBankReconcileMarkSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['merc_id', 'trade_date', 'status']