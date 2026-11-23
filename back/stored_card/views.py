from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import (
    BatchStatus,
    CardStatus,
    MemberCard,
    MemberCardBatch,
    StoredCard,
    StoredCardBatch,
    StoredCardFace,
    StoredCardReward,
)
from .serializers import (
    MemberCardBatchCreateSerializer,
    MemberCardBatchSerializer,
    MemberCardRedeemSerializer,
    MemberCardSerializer,
    StoredCardBatchCreateSerializer,
    StoredCardBatchSerializer,
    StoredCardFaceSerializer,
    StoredCardOnlineIssueSerializer,
    StoredCardRedeemSerializer,
    StoredCardRewardSerializer,
    StoredCardSerializer,
)


class StaffWriteMixin:
    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class StoredCardFaceViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    queryset = StoredCardFace.objects.all().select_related('product')
    serializer_class = StoredCardFaceSerializer
    filterset_fields = ('status', 'product')
    search_fields = ('name',)


class StoredCardBatchViewSet(viewsets.ModelViewSet):
    queryset = StoredCardBatch.objects.select_related('face', 'owner', 'operator').annotate(
        card_count=Count('cards'),
        pending_count=Count('cards', filter=Q(cards__status=CardStatus.PENDING)),
        redeemed_count=Count('cards', filter=Q(cards__status=CardStatus.REDEEMED)),
    )
    serializer_class = StoredCardBatchSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ('face', 'enabled_status', 'owner', 'division_uid')
    search_fields = ('batch_no', 'owner_name')

    def create(self, request, *args, **kwargs):
        serializer = StoredCardBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            batch, issued = services.create_batch(
                serializer.validated_data.pop('face'),
                serializer.validated_data.pop('total'),
                operator=request.user,
                **serializer.validated_data,
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        data = self.get_serializer(batch).data
        data['issued'] = issued
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def enable(self, request, pk=None):
        try:
            batch = services.enable_batch(self.get_object(), operator=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(batch).data)

    @action(detail=True, methods=['post'])
    def void(self, request, pk=None):
        try:
            batch = services.void_batch(
                self.get_object(), operator=request.user, remark=request.data.get('remark', ''),
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(batch).data)

    @action(detail=True, methods=['get'])
    def print_keys(self, request, pk=None):
        batch = self.get_object()
        limit = min(int(request.query_params.get('limit', 50)), 500)
        cards = batch.cards.filter(
            status__in=[CardStatus.PENDING, CardStatus.REDEEMED],
        ).order_by('id')[:limit]
        rows = [
            {
                'card_no': card.card_no,
                'key': services.decrypt_key(card.key_cipher),
                'key_mask': card.key_mask,
                'status': card.status,
            }
            for card in cards
        ]
        return Response({'batch_no': batch.batch_no, 'count': len(rows), 'items': rows})


class StoredCardViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StoredCardSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('status', 'source', 'batch', 'face')
    search_fields = ('card_no', 'pay_order_id')

    def get_queryset(self):
        qs = StoredCard.objects.select_related('face', 'batch', 'pay_user', 'redeem_user', 'reward')
        if self.request.user.is_staff:
            return qs
        return qs.filter(Q(pay_user=self.request.user) | Q(redeem_user=self.request.user))

    @action(detail=False, methods=['post'])
    def redeem(self, request):
        serializer = StoredCardRedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            card, reward, created = services.redeem_card(
                card_no=serializer.validated_data.get('card_no', ''),
                key=serializer.validated_data.get('key', ''),
                user=request.user,
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        data = StoredCardSerializer(card).data
        data['reward'] = StoredCardRewardSerializer(reward).data if reward else None
        data['created'] = created
        return Response(data)

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def issue_online(self, request):
        serializer = StoredCardOnlineIssueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            card, created = services.issue_online_card(
                data['face'], data['pay_order_id'], data.get('pay_user'),
                expire_days=data.get('expire_days', 360),
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        body = StoredCardSerializer(card).data
        body['created'] = created
        return Response(body, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def mark_refunding(self, request, pk=None):
        try:
            card = services.mark_refunding(self.get_object(), remark=request.data.get('remark', ''))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(card).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def void(self, request, pk=None):
        try:
            card = services.void_card(self.get_object(), remark=request.data.get('remark', ''))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(card).data)

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def expire(self, request):
        count = services.expire_cards()
        return Response({'expired': count})

    @action(detail=False, methods=['get'])
    def summary(self, request):
        user = None if request.user.is_staff and request.query_params.get('all') == '1' else request.user
        return Response(services.card_summary(user))


class StoredCardRewardViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StoredCardRewardSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('batch', 'owner', 'customer', 'division_uid')

    def get_queryset(self):
        qs = StoredCardReward.objects.select_related('owner', 'customer', 'batch')
        if self.request.user.is_staff:
            return qs
        return qs.filter(Q(owner=self.request.user) | Q(customer=self.request.user))


class MemberCardBatchViewSet(viewsets.ModelViewSet):
    queryset = MemberCardBatch.objects.all()
    serializer_class = MemberCardBatchSerializer
    permission_classes = [IsAdminUser]
    filterset_fields = ('status',)

    def create(self, request, *args, **kwargs):
        serializer = MemberCardBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            batch, passwords = services.create_member_batch(**serializer.validated_data)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        data = self.get_serializer(batch).data
        cards = list(batch.cards.order_by('id').values_list('card_number', flat=True))
        data['issued'] = [
            {'card_number': number, 'password': password}
            for number, password in zip(cards, passwords)
        ]
        return Response(data, status=status.HTTP_201_CREATED)


class MemberCardViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MemberCardSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ('batch', 'status', 'use_user')
    search_fields = ('card_number',)

    def get_queryset(self):
        qs = MemberCard.objects.select_related('batch', 'use_user')
        if self.request.user.is_staff:
            return qs
        return qs.filter(use_user=self.request.user)

    @action(detail=False, methods=['post'])
    def redeem(self, request):
        serializer = MemberCardRedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            card, created = services.redeem_member_card(
                serializer.validated_data['card_number'],
                serializer.validated_data['password'],
                request.user,
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        data = self.get_serializer(card).data
        data['created'] = created
        return Response(data)