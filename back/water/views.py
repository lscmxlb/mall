from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from products.models import Product

from . import bucket_services, services
from .models import (
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseCompany,
    BucketLeaseContract,
    BucketLifecycleLog,
    DepositLog,
    TicketAccount,
    TicketLog,
    WaterProductConfig,
)
from .serializers import (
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
    DebtPaySerializer,
    DepositLogSerializer,
    DepositPaySerializer,
    DepositRefundSerializer,
    EmptyBucketReturnSerializer,
    LeaseBillingSerializer,
    TicketAccountSerializer,
    TicketAdjustSerializer,
    TicketLogSerializer,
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


class WaterProductConfigViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    queryset = WaterProductConfig.objects.select_related('product').all()
    serializer_class = WaterProductConfigSerializer
    filterset_fields = ['product', 'status']


class TicketAccountViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TicketAccount.objects.select_related('user', 'product').all()
    serializer_class = TicketAccountSerializer
    filterset_fields = ['user', 'product', 'status']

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


class TicketLogViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TicketLog.objects.select_related('user', 'account').all()
    serializer_class = TicketLogSerializer
    filterset_fields = ['user', 'account', 'type', 'order_id']


class BucketDepositViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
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


class DepositLogViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
    queryset = DepositLog.objects.select_related('user').all()
    serializer_class = DepositLogSerializer
    filterset_fields = ['user', 'type', 'status']


class BucketCreditViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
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


class BucketDebtViewSet(OwnedReadMixin, viewsets.ReadOnlyModelViewSet):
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


class BucketLeaseCompanyViewSet(StaffWriteMixin, viewsets.ModelViewSet):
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


class BucketLeaseContractViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    queryset = BucketLeaseContract.objects.select_related('lease_company').all()
    serializer_class = BucketLeaseContractSerializer
    filterset_fields = ['lease_company', 'status']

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


class BucketInstanceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BucketInstance.objects.select_related(
        'lease_company', 'lease_contract', 'product', 'store', 'customer',
    ).all()
    serializer_class = BucketInstanceSerializer
    filterset_fields = ['current_state', 'current_holder_type', 'lease_company', 'store', 'customer']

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


class BucketLeaseBillingViewSet(viewsets.ReadOnlyModelViewSet):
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
            'recent_logs': TicketLogSerializer(logs, many=True).data,
        })