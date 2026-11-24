from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from core.query_filters import QueryFilterMixin

from . import services
from .models import (
    BrokerageDebt,
    BrokerageFrozen,
    BrokerageLog,
    BrokerageRule,
    GroupLeaderApply,
    LeaderApply,
    SalesmanAccount,
    SalesmanCustomer,
    SalesmanSetting,
    SpreadApply,
    SpreadRelation,
    Withdrawal,
)
from .serializers import (
    AuditSerializer,
    BrokerageDebtSerializer,
    BrokerageFrozenSerializer,
    BrokerageLogSerializer,
    BrokerageRuleSerializer,
    BrokerageSummarySerializer,
    GroupLeaderApplyCreateSerializer,
    GroupLeaderApplySerializer,
    LeaderApplyCreateSerializer,
    LeaderApplySerializer,
    SalesmanAccountSerializer,
    SalesmanCustomerCreateSerializer,
    SalesmanCustomerSerializer,
    SalesmanGiftSerializer,
    SalesmanRecoverySerializer,
    SalesmanSettingSerializer,
    SalesmanVisitSerializer,
    SpreadApplyCreateSerializer,
    SpreadApplySerializer,
    SpreadBindSerializer,
    SpreadRelationSerializer,
    TeamPerformanceSerializer,
    WithdrawalApplySerializer,
    WithdrawalAuditSerializer,
    WithdrawalSerializer,
)


def _error(detail):
    return Response({'detail': str(detail)}, status=status.HTTP_400_BAD_REQUEST)


class OwnedViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    owner_field = 'user'
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(**{self.owner_field: self.request.user})


class BrokerageRuleViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = BrokerageRule.objects.select_related('base_product')
    serializer_class = BrokerageRuleSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ('division_uid', 'target_type', 'target_id', 'base_product', 'brokerage_mode', 'status')


class SpreadRelationViewSet(OwnedViewSet):
    queryset = SpreadRelation.objects.select_related('user', 'spreader')
    serializer_class = SpreadRelationSerializer

    @action(detail=False, methods=['post'])
    def bind(self, request):
        serializer = SpreadBindSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            relation, created = services.bind_spread(
                request.user, serializer.validated_data['spreader'],
                source=serializer.validated_data.get('source', ''),
            )
        except ValueError as exc:
            return _error(exc)
        data = SpreadRelationSerializer(relation).data
        data['created'] = created
        return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def unbind(self, request, pk=None):
        relation = self.get_object()
        relation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BrokerageLogViewSet(OwnedViewSet):
    queryset = BrokerageLog.objects.select_related('user')
    serializer_class = BrokerageLogSerializer
    filterset_fields = ('log_type', 'status', 'source_type', 'order_sn')
    search_fields = ('title', 'mark', 'order_sn')

    @action(detail=False, methods=['get'])
    def summary(self, request):
        user = request.user
        if request.user.is_staff and request.query_params.get('user'):
            from django.contrib.auth import get_user_model
            user = get_user_model().objects.filter(pk=request.query_params['user']).first() or request.user
        debts = BrokerageDebt.objects.filter(user=user, status=0)
        debt_total = sum((row.debt_amount - row.repaid_amount for row in debts), start=0)
        data = {
            'available': services.available_balance(user),
            'frozen': services.frozen_balance(user),
            'total': services.total_balance(user),
            'debt': debt_total,
        }
        return Response(BrokerageSummarySerializer(data).data)


class BrokerageFrozenViewSet(OwnedViewSet):
    queryset = BrokerageFrozen.objects.select_related('user', 'log')
    serializer_class = BrokerageFrozenSerializer
    filterset_fields = ('status',)


class BrokerageDebtViewSet(OwnedViewSet):
    queryset = BrokerageDebt.objects.select_related('user')
    serializer_class = BrokerageDebtSerializer
    filterset_fields = ('status',)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def repay(self, request, pk=None):
        amount = request.data.get('amount')
        try:
            debt = services.repay_brokerage_debt(
                self.get_object(), amount, remark=request.data.get('remark', ''),
            )
        except (ValueError, TypeError) as exc:
            return _error(exc)
        return Response(self.get_serializer(debt).data)


class SalesmanSettingViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SalesmanSetting.objects.all()
    serializer_class = SalesmanSettingSerializer
    permission_classes = [IsAdminUser]
    search_fields = ('key',)


class SalesmanCustomerViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = SalesmanCustomer.objects.select_related('salesman', 'customer')
    permission_classes = [IsAuthenticated]
    filterset_fields = ('follow_status', 'bind_status', 'is_history', 'customer')
    search_fields = ('customer_name', 'customer_phone')

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(salesman=self.request.user)

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return SalesmanCustomerCreateSerializer
        return SalesmanCustomerSerializer

    def perform_create(self, serializer):
        salesman = serializer.validated_data.pop('salesman', None) if self.request.user.is_staff else None
        salesman = salesman or self.request.user
        self._ensure_unique(serializer.validated_data, salesman)
        serializer.save(salesman=salesman)

    def perform_update(self, serializer):
        salesman = serializer.validated_data.pop('salesman', None) if self.request.user.is_staff else None
        salesman = salesman or serializer.instance.salesman
        self._ensure_unique(serializer.validated_data, salesman, exclude_pk=serializer.instance.pk)
        serializer.save(salesman=salesman)

    @staticmethod
    def _ensure_unique(data, salesman, exclude_pk=None):
        phone = data.get('customer_phone')
        name = data.get('customer_name')
        if phone is None or name is None:
            return
        qs = SalesmanCustomer.objects.filter(
            salesman=salesman, customer_phone=phone, customer_name=name,
        )
        if exclude_pk:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise ValidationError({'detail': '该业务员下已存在同名同手机号客户'})

    @action(detail=True, methods=['post'])
    def visit(self, request, pk=None):
        serializer = SalesmanVisitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        row = services.record_customer_visit(
            self.get_object(),
            follow_status=data.get('follow_status'),
            bind_status=data.get('bind_status'),
            visited_at=data.get('visited_at'),
        )
        return Response(SalesmanCustomerSerializer(row).data)

    @action(detail=True, methods=['post'])
    def revisit(self, request, pk=None):
        serializer = SalesmanVisitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        row = services.record_customer_revisit(
            self.get_object(),
            next_revisit_time=data.get('next_revisit_time'),
            visited_at=data.get('visited_at'),
        )
        return Response(SalesmanCustomerSerializer(row).data)


class SalesmanAccountViewSet(OwnedViewSet):
    queryset = SalesmanAccount.objects.select_related('salesman', 'customer')
    serializer_class = SalesmanAccountSerializer
    owner_field = 'salesman'
    filterset_fields = ('record_type', 'order_sn', 'division_uid')
    search_fields = ('customer_name', 'order_sn', 'remark')

    @action(detail=False, methods=['post'])
    def gift(self, request):
        serializer = SalesmanGiftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        salesman = data.pop('salesman', None) if request.user.is_staff else None
        try:
            record, created = services.record_salesman_gift(
                salesman or request.user, **data,
            )
        except ValueError as exc:
            return _error(exc)
        body = self.get_serializer(record).data
        body['created'] = created
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=False, methods=['post'])
    def recovery(self, request):
        serializer = SalesmanRecoverySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        salesman = data.pop('salesman', None) if request.user.is_staff else None
        try:
            record, created = services.record_salesman_recovery(
                salesman or request.user, **data,
            )
        except ValueError as exc:
            return _error(exc)
        body = self.get_serializer(record).data
        body['created'] = created
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class SpreadApplyViewSet(
    QueryFilterMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = SpreadApply.objects.select_related('applicant', 'audit_by', 'leader_supervisor')
    serializer_class = SpreadApplySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('status', 'apply_leader')

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(applicant=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = SpreadApplyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        apply = services.submit_spread_apply(request.user, **serializer.validated_data)
        return Response(self.get_serializer(apply).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def audit(self, request, pk=None):
        serializer = AuditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            apply, leader_apply = services.audit_spread_apply(
                self.get_object(),
                approve=serializer.validated_data['approve'],
                auditor=request.user,
                reason=serializer.validated_data.get('remark', ''),
            )
        except ValueError as exc:
            return _error(exc)
        data = self.get_serializer(apply).data
        data['leader_apply'] = LeaderApplySerializer(leader_apply).data if leader_apply else None
        return Response(data)


class LeaderApplyViewSet(
    QueryFilterMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = LeaderApply.objects.select_related('applicant', 'supervisor', 'audit_by', 'store')
    serializer_class = LeaderApplySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('status', 'source')

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(Q(applicant=self.request.user) | Q(supervisor=self.request.user))

    def create(self, request, *args, **kwargs):
        serializer = LeaderApplyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        apply = services.submit_leader_apply(request.user, **serializer.validated_data)
        return Response(self.get_serializer(apply).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def audit(self, request, pk=None):
        serializer = AuditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            apply = services.audit_leader_apply(
                self.get_object(),
                approve=serializer.validated_data['approve'],
                auditor=request.user,
                remark=serializer.validated_data.get('remark', ''),
                store=serializer.validated_data.get('store'),
            )
        except ValueError as exc:
            return _error(exc)
        return Response(self.get_serializer(apply).data)


class GroupLeaderApplyViewSet(
    QueryFilterMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = GroupLeaderApply.objects.select_related('applicant', 'store', 'audit_by')
    serializer_class = GroupLeaderApplySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('status', 'apply_type', 'store')

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(applicant=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = GroupLeaderApplyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            apply = services.submit_group_leader_apply(
                request.user,
                apply_type=serializer.validated_data.get('apply_type', 1),
                store=serializer.validated_data.get('store'),
                payload=serializer.validated_data.get('payload'),
            )
        except ValueError as exc:
            return _error(exc)
        return Response(self.get_serializer(apply).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def audit(self, request, pk=None):
        serializer = AuditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            apply = services.audit_group_leader_apply(
                self.get_object(),
                approve=serializer.validated_data['approve'],
                auditor=request.user,
                remark=serializer.validated_data.get('remark', ''),
            )
        except ValueError as exc:
            return _error(exc)
        return Response(self.get_serializer(apply).data)

class TeamPerformanceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from django.contrib.auth import get_user_model

        target = request.user
        if request.user.is_staff and request.query_params.get('user'):
            target = get_user_model().objects.filter(pk=request.query_params['user']).first() or target
        depth = int(request.query_params.get('depth') or 3)
        data = services.team_performance(target, depth=max(1, min(depth, 5)))
        return Response(TeamPerformanceSerializer(data).data)


class WithdrawalViewSet(
    QueryFilterMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Withdrawal.objects.select_related('user', 'audit_by')
    serializer_class = WithdrawalSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('status', 'method', 'user')
    search_fields = ('real_name', 'bank_account', 'alipay_account')

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = WithdrawalApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            row = services.apply_withdrawal(request.user, **serializer.validated_data)
        except ValueError as exc:
            return _error(exc)
        return Response(self.get_serializer(row).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def audit(self, request, pk=None):
        serializer = WithdrawalAuditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            row = services.audit_withdrawal(
                self.get_object(), audit_by=request.user, **serializer.validated_data,
            )
        except ValueError as exc:
            return _error(exc)
        return Response(self.get_serializer(row).data)
