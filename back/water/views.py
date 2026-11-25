from django.contrib.auth import get_user_model
from django.db.models import Count, Max, OuterRef, Prefetch, Q, Subquery
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.query_filters import QueryFilterMixin
from products.models import Product

from . import bucket_services, operations, services
from users.models import CustomerGroup, set_user_customer_group

from .models import (
    AdExchangeRecord,
    AdExchangeRule,
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseCompany,
    BucketLeaseContract,
    BucketLifecycleLog,
    DepositLog,
    EnterpriseCustomer,
    TicketAccount,
    TicketLog,
    WaterProductConfig,
)
from .serializers import (
    AdExchangeRecordSerializer,
    AdExchangeRequestSerializer,
    AdExchangeRuleSerializer,
    BillingStatusSerializer,
    BucketBatchRegisterSerializer,
    BucketCreditSerializer,
    BucketDebtSerializer,
    BucketDepositSerializer,
    BucketInstanceSerializer,
    BucketLeaseBillingSerializer,
    BucketLeaseCompanySerializer,
    BucketLeaseContractSerializer,
    BucketLifecycleLogSerializer,
    BucketTransitionSerializer,
    CreditChangeSerializer,
    CreditGrantSerializer,
    CustomerGroupSerializer,
    DebtPaySerializer,
    DepositLogSerializer,
    DepositPaySerializer,
    DepositRefundSerializer,
    EmptyBucketReturnSerializer,
    EnterpriseCustomerSerializer,
    LeaseBillingSerializer,
    RedemptionLookupSerializer,
    RedemptionRedeemSerializer,
    TicketAccountSerializer,
    TicketAdjustSerializer,
    TicketLogSerializer,
    WaterCustomerSerializer,
    WaterProductConfigSerializer,
)

User = get_user_model()


class StaffWriteMixin:
    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class OwnedReadMixin:
    """普通用户只看自己；staff 看全部。"""

    owner_field = 'user'

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(**{self.owner_field: self.request.user})


class WaterProductConfigViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = WaterProductConfig.objects.select_related('product', 'base_product').all()
    serializer_class = WaterProductConfigSerializer
    filterset_fields = ['product', 'status', 'water_type']
    search_fields = ['product__title']


class CustomerGroupViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = CustomerGroup.objects.all()
    serializer_class = CustomerGroupSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['is_enterprise', 'status']
    search_fields = ['name', 'code', 'remark']


class EnterpriseCustomerViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = EnterpriseCustomer.objects.select_related(
        'user', 'user__customer_profile__customer_group',
    ).prefetch_related(
        'stored_card_faces',
    )
    serializer_class = EnterpriseCustomerSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status']
    search_fields = ['company_name', 'contact_name', 'contact_phone', 'user__username', 'user__first_name']

    def perform_create(self, serializer):
        row = serializer.save()
        group_id = self.request.data.get('customer_group')
        if group_id:
            set_user_customer_group(row.user, group_id)

    def perform_update(self, serializer):
        row = serializer.save()
        group_id = self.request.data.get('customer_group')
        if group_id is not None:
            set_user_customer_group(row.user, group_id or None)


class AdExchangeRuleViewSet(QueryFilterMixin, viewsets.ModelViewSet):
    queryset = AdExchangeRule.objects.select_related('product').all()
    serializer_class = AdExchangeRuleSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status', 'product']
    search_fields = ['name', 'product__title']


class AdExchangeRecordViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = AdExchangeRecord.objects.select_related('user', 'rule').all()
    serializer_class = AdExchangeRecordSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ['status', 'rule', 'user']
    search_fields = ['user__username', 'user__first_name', 'rule__name']


class ProductScopeView(APIView):
    """按客户分组批量设置商品可见范围；group 为空表示普通客户可见。"""

    permission_classes = [IsAdminUser]

    def get(self, request):
        group_id = request.query_params.get('group') or None
        qs = Product.objects.filter(is_deleted=False) if hasattr(Product, 'is_deleted') else Product.objects.all()
        if group_id:
            qs = qs.filter(visible_group_id=group_id)
        else:
            qs = qs.filter(visible_group__isnull=True)
        return Response({
            'count': qs.count(),
            'results': [
                {'id': row.id, 'title': row.title, 'status': row.status}
                for row in qs.order_by('id')[:500]
            ],
        })

    def post(self, request):
        group_id = request.data.get('group') or None
        product_ids = request.data.get('product_ids') or []
        if group_id and not CustomerGroup.objects.filter(pk=group_id).exists():
            return Response({'error': '客户分组不存在'}, status=status.HTTP_400_BAD_REQUEST)
        updated = Product.objects.filter(pk__in=product_ids).update(visible_group_id=group_id)
        return Response({'updated': updated, 'group': group_id})


class AdExchangeView(APIView):
    """广告积分换水：后台可代兑换，客户端仅能兑换本人账号。"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user.is_staff and request.query_params.get('user'):
            return Response({'error': '无权查看其他用户'}, status=status.HTTP_403_FORBIDDEN)
        if user.is_staff and request.query_params.get('user'):
            user = User.objects.filter(pk=request.query_params['user']).first()
            if user is None:
                return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
        rules = AdExchangeRule.objects.select_related('product').filter(status=True)
        records = AdExchangeRecord.objects.select_related('rule', 'user').filter(
            user=user,
        ).order_by('-id')[:20]
        return Response({
            'points_balance': services.ad_points_balance(user),
            'rules': AdExchangeRuleSerializer(rules, many=True).data,
            'records': AdExchangeRecordSerializer(records, many=True).data,
        })

    def post(self, request):
        serializer = AdExchangeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        rule = AdExchangeRule.objects.filter(pk=data['rule']).first()
        if rule is None:
            return Response({'error': '兑换规则不存在'}, status=status.HTTP_404_NOT_FOUND)
        user = request.user
        operator = request.user.username
        if not request.user.is_staff:
            if data.get('user') and data['user'] != request.user.pk:
                return Response({'error': '只能兑换本人账号'}, status=status.HTTP_403_FORBIDDEN)
        else:
            if data.get('user'):
                user = User.objects.filter(pk=data['user']).first()
                if user is None:
                    return Response({'error': '用户不存在'}, status=status.HTTP_404_NOT_FOUND)
            operator = data.get('operator') or request.user.username
        try:
            record, _ = services.exchange_ad_points(user, rule, operator=operator)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AdExchangeRecordSerializer(record).data, status=status.HTTP_201_CREATED)


class TicketAccountViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TicketAccount.objects.select_related('user', 'product').all()
    serializer_class = TicketAccountSerializer
    filterset_fields = ['user', 'product', 'status']
    search_fields = [
        'ticket_no', 'user__username', 'user__first_name', 'user__last_name',
        'user__email', 'user__admin_profile__phone',
    ]

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def adjust(self, request, pk=None):
        account = self.get_object()
        serializer = TicketAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            log, created = services.adjust_ticket(
                account.user, account.product, data['change_buckets'],
                operator=request.user.username, remark=data['remark'],
                source_id=data.get('source_id'),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {'log': TicketLogSerializer(log).data, 'created': created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['get'], permission_classes=[IsAdminUser])
    def reconcile(self, request, pk=None):
        account = self.get_object()
        return Response(services.account_diff(account))


class TicketLogViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TicketLog.objects.select_related('user', 'account').all()
    serializer_class = TicketLogSerializer
    filterset_fields = ['user', 'account', 'type', 'order_id']
    search_fields = ['remark', 'user__username', 'user__first_name', 'user__last_name']


class BucketDepositViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = BucketDeposit.objects.select_related('user').all()
    serializer_class = BucketDepositSerializer
    filterset_fields = ['user', 'status', 'order_id']

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def pay(self, request):
        serializer = DepositPaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.get(pk=data['user'])
        deposit, paid_total = services.record_deposit_payment(
            user, count=data['count'], amount=data['amount'],
            order_id=data['order_id'], pay_type=data['pay_type'],
            pay_order_id_text=data['pay_order_id_text'], remark=data['remark'],
        )
        return Response(
            {
                'deposit': BucketDepositSerializer(deposit).data,
                'paid_total': str(paid_total),
            },
            status=status.HTTP_201_CREATED,
        )


    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def refund(self, request):
        serializer = DepositRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.get(pk=data['user'])
        try:
            log = services.refund_deposit(
                user, count=data['count'], amount=data['amount'],
                order_id=data['order_id'], operator=request.user.username,
                remark=data['remark'],
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                'log': DepositLogSerializer(log).data,
                'balance': services.outstanding_deposit_count(user),
            },
            status=status.HTTP_201_CREATED,
        )


class DepositLogViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = DepositLog.objects.select_related('user').all()
    serializer_class = DepositLogSerializer
    filterset_fields = ['user', 'type', 'status']


class BucketCreditViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = BucketCredit.objects.select_related('user', 'product').all()
    serializer_class = BucketCreditSerializer
    filterset_fields = ['user', 'product']

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def grant(self, request):
        serializer = CreditGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.get(pk=data['user'])
        product = None
        if data.get('product'):
            product = Product.objects.get(pk=data['product'])
        pool = services.grant_credit(user, data['count'], product=product)
        return Response(BucketCreditSerializer(pool).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def reserve(self, request, pk=None):
        pool = self.get_object()
        serializer = CreditChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.reserve_pool_credit(pool, serializer.validated_data['count'])
        return Response({
            'credit': BucketCreditSerializer(result['pool']).data,
            'reserved': result['reserved'],
            'shortfall': result['shortfall'],
        })

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def release(self, request, pk=None):
        pool = self.get_object()
        serializer = CreditChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        released = services.release_credit(pool, serializer.validated_data['count'])
        pool.refresh_from_db()
        return Response({
            'credit': BucketCreditSerializer(pool).data,
            'released': released,
        })


class BucketDebtViewSet(QueryFilterMixin, OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = BucketDebt.objects.select_related('user', 'store', 'product').all()
    serializer_class = BucketDebtSerializer
    filterset_fields = ['user', 'status', 'order_id', 'product']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def pay(self, request, pk=None):
        debt = self.get_object()
        serializer = DebtPaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        debt, created = services.pay_bucket_debt(debt, operator=request.user.username)
        return Response(
            {'debt': BucketDebtSerializer(debt).data, 'changed': created},
            status=status.HTTP_200_OK,
        )


class BucketLeaseCompanyViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = BucketLeaseCompany.objects.all()
    serializer_class = BucketLeaseCompanySerializer
    filterset_fields = ['status']
    search_fields = ['company_name', 'contact_name', 'phone']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def register_batch(self, request, pk=None):
        company = self.get_object()
        serializer = BucketBatchRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        contract = None
        if data.get('contract'):
            contract = BucketLeaseContract.objects.get(pk=data['contract'])
        product = Product.objects.get(pk=data['product']) if data.get('product') else None
        buckets = bucket_services.register_bucket_batch(
            company, count=data['count'], contract=contract,
            prefix=data['prefix'], spec=data['spec'], product=product,
            factory_id=data['factory_id'],
        )
        return Response(
            {'created': len(buckets), 'bucket_nos': [b.bucket_no for b in buckets]},
            status=status.HTTP_201_CREATED,
        )


class BucketLeaseContractViewSet(QueryFilterMixin, StaffWriteMixin, viewsets.ModelViewSet):
    queryset = BucketLeaseContract.objects.select_related('lease_company').all()
    serializer_class = BucketLeaseContractSerializer
    filterset_fields = ['lease_company', 'status']
    search_fields = ['contract_no', 'lease_company__company_name']

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def generate_billing(self, request, pk=None):
        contract = self.get_object()
        serializer = LeaseBillingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        billing = bucket_services.generate_lease_billing(
            contract, data['period_start'], data['period_end'], remark=data['remark'],
        )
        return Response(BucketLeaseBillingSerializer(billing).data)


class BucketInstanceViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = BucketInstance.objects.select_related(
        'lease_company', 'lease_contract', 'product', 'store', 'customer',
    ).all()
    serializer_class = BucketInstanceSerializer
    filterset_fields = ['current_state', 'current_holder_type', 'lease_company', 'store', 'customer']
    search_fields = [
        'bucket_no', 'bucket_code', 'customer__username',
        'customer__first_name', 'customer__last_name',
    ]

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'logs', 'scan', 'return_empty'):
            return [IsAuthenticated()]
        return [IsAdminUser()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_staff:
            return qs
        return qs.filter(customer=self.request.user)

    @action(detail=False, methods=['get'])
    def scan(self, request):
        code = request.query_params.get('code', '')
        bucket = bucket_services.find_bucket(code)
        if bucket is None:
            return Response({'error': '未找到该桶编号'}, status=status.HTTP_404_NOT_FOUND)
        if not request.user.is_staff and bucket.customer_id != request.user.pk:
            return Response({'error': '未找到该桶编号'}, status=status.HTTP_404_NOT_FOUND)
        return Response(BucketInstanceSerializer(bucket).data)

    @action(detail=False, methods=['post'])
    def return_empty(self, request):
        if not request.user.is_staff and not hasattr(request.user, 'water_delivery_profile'):
            return Response({'error': '仅管理员或配送员可登记空桶回收'}, status=status.HTTP_403_FORBIDDEN)
        serializer = EmptyBucketReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        codes = data['bucket_nos']
        buckets = [
            bucket_services.find_bucket(code) for code in codes
        ]
        if any(bucket is None for bucket in buckets):
            return Response({'error': '存在未知桶编号'}, status=status.HTTP_400_BAD_REQUEST)
        customer = None
        if data.get('customer'):
            customer = User.objects.get(pk=data['customer'])
        if not request.user.is_staff:
            if customer is not None and customer.pk != request.user.pk:
                return Response({'error': '不能为其他客户登记回收'}, status=status.HTTP_403_FORBIDDEN)
            customer = None
        if customer is None:
            customer_ids = {bucket.customer_id for bucket in buckets}
            if len(customer_ids) != 1 or None in customer_ids:
                return Response({'error': '桶未绑定统一客户，请指定客户'}, status=status.HTTP_400_BAD_REQUEST)
            customer = User.objects.get(pk=customer_ids.pop())
        store = None
        if data.get('store'):
            from store.models import Store
            store = Store.objects.filter(pk=data['store']).first()
        if store is None and not request.user.is_staff:
            profile = getattr(request.user, 'water_delivery_profile', None)
            store = profile.store if profile else None
        try:
            result = bucket_services.batch_empty_return(
                codes, customer=customer, store=store, operator=request.user,
                refund_deposit=data['refund_deposit'],
                refund_unit_price=data['unit_price'], remark=data['remark'],
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'buckets': [BucketInstanceSerializer(row['bucket']).data for row in result['returned']],
            'logs': [BucketLifecycleLogSerializer(row['log']).data for row in result['returned']],
            'refund_count': result['refund_count'],
            'deposit_log': (
                DepositLogSerializer(result['deposit_log']).data
                if result['deposit_log'] else None
            ),
            'deposit_balance': services.outstanding_deposit_count(customer),
        })

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def transition(self, request, pk=None):
        bucket = self.get_object()
        serializer = BucketTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        store = None
        if data.get('store'):
            from store.models import Store
            store = Store.objects.get(pk=data['store'])
        customer = None
        if data.get('customer'):
            customer = User.objects.get(pk=data['customer'])
        try:
            bucket, log = bucket_services.transition_bucket(
                bucket, data['to_state'], data['event'],
                operator=request.user, operator_type='admin', store=store,
                vehicle_id=data['vehicle_id'], customer=customer,
                remark=data['remark'],
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'bucket': BucketInstanceSerializer(bucket).data,
            'log': BucketLifecycleLogSerializer(log).data,
        })

    @action(detail=True, methods=['get'])
    def logs(self, request, pk=None):
        bucket = self.get_object()
        qs = BucketLifecycleLog.objects.filter(bucket=bucket).select_related('operator', 'store', 'customer')
        return Response(BucketLifecycleLogSerializer(qs, many=True).data)


class BucketLeaseBillingViewSet(QueryFilterMixin, viewsets.ReadOnlyModelViewSet):
    queryset = BucketLeaseBilling.objects.select_related('contract').all()
    serializer_class = BucketLeaseBillingSerializer
    filterset_fields = ['contract', 'status']

    def get_permissions(self):
        return [IsAdminUser()]

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        return self._set_status(request, 1)

    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        return self._set_status(request, 2)

    @action(detail=True, methods=['post'])
    def void(self, request, pk=None):
        return self._set_status(request, 3)

    def _set_status(self, request, status_code):
        billing = self.get_object()
        remark = request.data.get('remark', '')
        try:
            billing = bucket_services.update_lease_billing_status(
                billing, status_code, operator=request.user.username, remark=remark,
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BucketLeaseBillingSerializer(billing).data)


class WaterCustomerViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WaterCustomerSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        from water_delivery.models import DeliveryOrder

        qs = User.objects.filter(
            Q(water_ticket_accounts__isnull=False)
            | Q(water_bucket_deposits__isnull=False)
            | Q(water_deposit_logs__isnull=False)
            | Q(water_bucket_debts__isnull=False)
            | Q(water_bucket_credits__isnull=False)
            | Q(water_delivery_orders__isnull=False)
            | Q(water_ticket_verifies__isnull=False)
            | Q(water_bucket_instances__isnull=False)
        ).distinct().select_related('admin_profile').prefetch_related(
            Prefetch(
                'water_ticket_accounts',
                queryset=TicketAccount.objects.select_related('product'),
            ),
            'water_bucket_deposits',
            'water_deposit_logs',
            'water_bucket_debts',
            'water_bucket_credits',
        ).annotate(
            delivery_count=Count('water_delivery_orders', distinct=True),
            last_delivery_at=Max('water_delivery_orders__created_at'),
            last_order_sn=Subquery(
                DeliveryOrder.objects.filter(user_id=OuterRef('pk'))
                .order_by('-created_at')
                .values('order_sn')[:1],
            ),
        )
        keyword = (
            self.request.query_params.get('keyword')
            or self.request.query_params.get('q')
            or self.request.query_params.get('search')
            or ''
        ).strip()
        if keyword:
            qs = qs.filter(
                Q(username__icontains=keyword)
                | Q(first_name__icontains=keyword)
                | Q(last_name__icontains=keyword)
                | Q(email__icontains=keyword)
                | Q(admin_profile__phone__icontains=keyword)
            )
        return qs.order_by('-last_delivery_at', '-id')

    @action(detail=True, methods=['get'], url_path='water')
    def water(self, request, pk=None):
        from water_delivery.models import DeliveryOrder, TicketVerify
        from water_delivery.serializers import (
            DeliveryOrderSerializer,
            TicketVerifySerializer,
        )

        user = self.get_object()
        accounts = TicketAccount.objects.filter(user=user).select_related('product')
        deposits = BucketDeposit.objects.filter(user=user)
        deposit_logs = DepositLog.objects.filter(user=user)
        credits = BucketCredit.objects.filter(user=user).select_related('product')
        debts = BucketDebt.objects.filter(user=user).select_related('store', 'product')
        ticket_logs = TicketLog.objects.filter(user=user).select_related('account')[:50]
        verifies = TicketVerify.objects.select_related(
            'ticket_account__product', 'store', 'verify_by', 'delivery_order',
        ).filter(user=user)[:30]
        orders = DeliveryOrder.objects.select_related(
            'store', 'delivery_man', 'vehicle', 'product', 'verify_record',
        ).filter(user=user).order_by('-created_at')[:30]
        buckets = BucketInstance.objects.select_related(
            'product', 'store', 'lease_company',
        ).filter(customer=user).order_by('-updated_at')[:50]
        return Response({
            'customer': WaterCustomerSerializer(user).data,
            'deposit_balance': services.outstanding_deposit_count(user),
            'accounts': TicketAccountSerializer(accounts, many=True).data,
            'ticket_logs': TicketLogSerializer(ticket_logs, many=True).data,
            'deposits': BucketDepositSerializer(deposits, many=True).data,
            'deposit_logs': DepositLogSerializer(deposit_logs, many=True).data,
            'credits': BucketCreditSerializer(credits, many=True).data,
            'debts': BucketDebtSerializer(debts, many=True).data,
            'verifies': TicketVerifySerializer(verifies, many=True).data,
            'delivery_orders': DeliveryOrderSerializer(orders, many=True).data,
            'buckets': BucketInstanceSerializer(buckets, many=True).data,
        })


class RedemptionLookupView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        serializer = RedemptionLookupSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return Response(operations.redemption_lookup(serializer.validated_data['keyword']))


class RedemptionRedeemView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request):
        serializer = RedemptionRedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            record, created = operations.redeem_tickets(
                account_id=data['ticket_account'],
                buckets=data['verify_buckets'],
                delivery_order_id=data.get('delivery_order'),
                verify_type=data.get('verify_type'),
                verify_code=data.get('verify_code', ''),
                store_id=data.get('store'),
                deposit_count=data.get('deposit_count'),
                consume_vehicle_stock=data.get('consume_vehicle_stock', False),
                bucket_nos=data.get('bucket_nos') or [],
                operator=request.user,
                remark=data.get('remark') or '后台核销',
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        from water_delivery.serializers import TicketVerifySerializer

        record.ticket_account.refresh_from_db()
        return Response(
            {
                'record': TicketVerifySerializer(record).data,
                'account': TicketAccountSerializer(record.ticket_account).data,
                'deposit_balance': services.outstanding_deposit_count(record.user),
                'created': created,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WaterReportView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        try:
            data = operations.water_report(
                request.query_params.get('start'),
                request.query_params.get('end'),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(data)


class WaterReconcileView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(operations.bucket_reconciliation())


class MyWaterSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        accounts = TicketAccount.objects.filter(user=user).select_related('product')
        credits = BucketCredit.objects.filter(user=user).select_related('product')
        debts = BucketDebt.objects.filter(user=user, status=0).select_related('product', 'store')
        deposits = BucketDeposit.objects.filter(user=user, status=1)
        logs = TicketLog.objects.filter(user=user).order_by('-id')[:20]
        return Response({
            'accounts': TicketAccountSerializer(accounts, many=True).data,
            'credits': BucketCreditSerializer(credits, many=True).data,
            'pending_debts': BucketDebtSerializer(debts, many=True).data,
            'paid_deposits': BucketDepositSerializer(deposits, many=True).data,
            'deposit_balance': services.outstanding_deposit_count(user),
            'points_balance': services.ad_points_balance(user),
            'recent_logs': TicketLogSerializer(logs, many=True).data,
        })