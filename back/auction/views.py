"""竞价拍卖 API（M4-11）。"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import AuctionHold, AuctionOffer, AuctionTopic, Bid, Buyer, Seller
from .serializers import (
    AuctionHoldSerializer,
    BidSerializer,
    BidWriteSerializer,
    BuyerSerializer,
    BuyerWriteSerializer,
    DepositWriteSerializer,
    OfferSerializer,
    OfferWriteSerializer,
    SellerSerializer,
    SellerWriteSerializer,
    TopicListSerializer,
    TopicSerializer,
    TopicWriteSerializer,
)


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _action_error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _obj(model, pk):
    return model.objects.filter(pk=pk).first() if pk else None


# ---------------------------------------------------------------------------
# 买方 / 卖方
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:view')
def buyer_list(request):
    qs = Buyer.objects.all()
    if request.GET.get('active') in ('1', 'true'):
        qs = qs.filter(is_active=True)
    return _paginate(request, qs.order_by('name'), BuyerSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:manage')
def buyer_create(request):
    serializer = BuyerWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner = None
    if data.get('partner_id'):
        from partners.models import BusinessPartner

        partner = BusinessPartner.objects.filter(pk=data['partner_id']).first()
    try:
        buyer = services.create_buyer(
            name=data['name'], contact=data.get('contact', ''),
            phone=data.get('phone', ''),
            deposit_balance=data.get('deposit_balance', 0), partner=partner,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(BuyerSerializer(buyer).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:manage')
def buyer_deposit(request, pk):
    buyer = _obj(Buyer, pk)
    if buyer is None:
        return Response({'error': '买方不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = DepositWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        buyer = services.adjust_deposit(
            buyer, serializer.validated_data['amount'], operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(BuyerSerializer(buyer).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:view')
def buyer_holds(request, pk):
    buyer = _obj(Buyer, pk)
    if buyer is None:
        return Response({'error': '买方不存在'}, status=status.HTTP_404_NOT_FOUND)
    qs = AuctionHold.objects.filter(buyer=buyer).select_related('buyer', 'topic')
    return _paginate(request, qs.order_by('-created_at'), AuctionHoldSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:view')
def seller_list(request):
    return _paginate(request, Seller.objects.order_by('name'), SellerSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:party:manage')
def seller_create(request):
    serializer = SellerWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner = None
    if data.get('partner_id'):
        from partners.models import BusinessPartner

        partner = BusinessPartner.objects.filter(pk=data['partner_id']).first()
    try:
        seller = services.create_seller(
            name=data['name'], contact=data.get('contact', ''),
            phone=data.get('phone', ''), partner=partner,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(SellerSerializer(seller).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 场次 / 拍品
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:view')
def topic_list(request):
    qs = AuctionTopic.objects.select_related('seller', 'winner')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    return _paginate(request, qs.order_by('-created_at'), TopicListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:manage')
def topic_create(request):
    serializer = TopicWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    seller = _obj(Seller, data.get('seller_id'))
    try:
        topic = services.create_topic(
            name=data.get('name', ''),
            auction_type=data.get('auction_type', AuctionTopic.AuctionType.ENGLISH),
            seller=seller, description=data.get('description', ''),
            deposit=data.get('deposit', 0), min_increment=data.get('min_increment', 1),
            starts_at=data.get('starts_at'), ends_at=data.get('ends_at'),
            operator=request.user,
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(TopicSerializer(topic).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:view')
def topic_detail(request, pk):
    topic = AuctionTopic.objects.select_related('seller', 'winner').filter(pk=pk).first()
    if topic is None:
        return Response({'error': '拍卖场次不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(TopicSerializer(topic).data)
    if not _has(request, 'auction:topic:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if topic.status == AuctionTopic.Status.CLOSED:
        return Response({'error': '已结束场次不能删除'}, status=status.HTTP_400_BAD_REQUEST)
    topic.delete()
    return Response({'ok': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:manage')
def topic_start(request, pk):
    topic = _obj(AuctionTopic, pk)
    if topic is None:
        return Response({'error': '拍卖场次不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.start_topic(topic, operator=request.user)
    except ValueError as exc:
        return _action_error(exc)
    return Response(TopicSerializer(topic).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:settle')
def topic_close(request, pk):
    topic = _obj(AuctionTopic, pk)
    if topic is None:
        return Response({'error': '拍卖场次不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.close_topic(topic)
    except ValueError as exc:
        return _action_error(exc)
    topic.refresh_from_db()
    return Response(TopicSerializer(topic).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:manage')
def topic_cancel(request, pk):
    topic = _obj(AuctionTopic, pk)
    if topic is None:
        return Response({'error': '拍卖场次不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.cancel_topic(topic, request.data.get('reason', ''))
    except ValueError as exc:
        return _action_error(exc)
    return Response(TopicSerializer(topic).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:manage')
def offer_create(request, pk):
    topic = _obj(AuctionTopic, pk)
    if topic is None:
        return Response({'error': '拍卖场次不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = OfferWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        offer = services.create_offer(
            topic, name=data.get('name', ''), description=data.get('description', ''),
            quantity=data.get('quantity', 1), uom=data.get('uom', ''),
            start_price=data.get('start_price', 0),
            reserve_price=data.get('reserve_price', 0),
        )
    except ValueError as exc:
        return _action_error(exc)
    return Response(OfferSerializer(offer).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 出价
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:bid:view')
def offer_bids(request, pk):
    offer = _obj(AuctionOffer, pk)
    if offer is None:
        return Response({'error': '拍品不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'POST':
        if not _has(request, 'auction:bid:create'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        serializer = BidWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        buyer = _obj(Buyer, data['buyer_id'])
        if buyer is None:
            return Response({'error': '买方不存在'}, status=status.HTTP_404_NOT_FOUND)
        try:
            bid = services.place_bid(
                offer, buyer, data['amount'], note=data.get('note', ''),
                operator=request.user,
            )
        except ValueError as exc:
            return _action_error(exc)
        return Response(BidSerializer(bid).data, status=status.HTTP_201_CREATED)
    qs = offer.bids.select_related('buyer', 'offer')
    if not _has(request, 'auction:topic:manage') and not _has(
            request, 'auction:bid:manage'):
        qs = qs.exclude(is_sealed=True)
    return _paginate(request, qs.order_by('-amount', 'created_at'), BidSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:bid:view')
def bid_list(request):
    qs = Bid.objects.select_related('buyer', 'offer')
    hidden = not (_has(request, 'auction:topic:manage') or _has(
        request, 'auction:bid:manage'))
    if hidden:
        qs = qs.exclude(is_sealed=True)
    if request.GET.get('offer'):
        qs = qs.filter(offer_id=request.GET['offer'])
    return _paginate(request, qs.order_by('-created_at'), BidSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('auction:topic:view')
def auction_stats(request):
    return Response(services.topic_stats())
