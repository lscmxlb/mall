"""竞价拍卖序列化（M4-11）。"""
from rest_framework import serializers

from .models import AuctionHold, AuctionOffer, AuctionTopic, Bid, Buyer, Seller


class SellerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seller
        fields = ['id', 'name', 'partner', 'contact', 'phone', 'is_active', 'created_at']


class AuctionHoldSerializer(serializers.ModelSerializer):
    buyer_name = serializers.CharField(source='buyer.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = AuctionHold
        fields = [
            'id', 'topic', 'buyer', 'buyer_name', 'amount', 'status',
            'status_display', 'released_at', 'created_at',
        ]


class BuyerSerializer(serializers.ModelSerializer):
    held_amount = serializers.SerializerMethodField()
    available_balance = serializers.SerializerMethodField()

    class Meta:
        model = Buyer
        fields = [
            'id', 'name', 'partner', 'contact', 'phone', 'deposit_balance',
            'held_amount', 'available_balance', 'is_active', 'created_at',
        ]

    def get_held_amount(self, obj):
        from .services import held_amount

        return str(held_amount(obj))

    def get_available_balance(self, obj):
        from .services import available_balance

        return str(available_balance(obj))


class OfferSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    bid_count = serializers.SerializerMethodField()

    class Meta:
        model = AuctionOffer
        fields = [
            'id', 'topic', 'code', 'name', 'description', 'quantity', 'uom',
            'start_price', 'reserve_price', 'current_price', 'status',
            'status_display', 'bid_count', 'created_at',
        ]

    def get_bid_count(self, obj):
        return obj.bids.count()


class TopicListSerializer(serializers.ModelSerializer):
    auction_type_display = serializers.CharField(
        source='get_auction_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    seller_name = serializers.CharField(source='seller.name', read_only=True, default='')
    winner_name = serializers.CharField(source='winner.name', read_only=True, default='')
    offer_count = serializers.SerializerMethodField()
    bid_count = serializers.SerializerMethodField()

    class Meta:
        model = AuctionTopic
        fields = [
            'id', 'code', 'name', 'description', 'auction_type', 'auction_type_display',
            'status', 'status_display', 'seller', 'seller_name', 'deposit',
            'min_increment', 'starts_at', 'ends_at', 'winner', 'winner_name',
            'winning_amount', 'closed_at', 'offer_count', 'bid_count', 'created_at',
        ]

    def get_offer_count(self, obj):
        return obj.offers.count()

    def get_bid_count(self, obj):
        return Bid.objects.filter(offer__topic=obj).count()


class TopicSerializer(TopicListSerializer):
    offers = OfferSerializer(many=True, read_only=True)
    holds = AuctionHoldSerializer(many=True, read_only=True)

    class Meta(TopicListSerializer.Meta):
        fields = TopicListSerializer.Meta.fields + ['offers', 'holds']


class BidSerializer(serializers.ModelSerializer):
    buyer_name = serializers.CharField(source='buyer.name', read_only=True)
    offer_name = serializers.CharField(source='offer.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Bid
        fields = [
            'id', 'offer', 'offer_name', 'buyer', 'buyer_name', 'amount',
            'is_sealed', 'status', 'status_display', 'note', 'created_at',
        ]


class TopicWriteSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    auction_type = serializers.ChoiceField(choices=AuctionTopic.AuctionType.choices,
                                           required=False)
    seller_id = serializers.IntegerField(required=False, allow_null=True)
    deposit = serializers.DecimalField(max_digits=18, decimal_places=2, required=False)
    min_increment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False)
    starts_at = serializers.DateTimeField(required=False, allow_null=True)
    ends_at = serializers.DateTimeField(required=False, allow_null=True)


class OfferWriteSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4, required=False)
    uom = serializers.CharField(required=False, allow_blank=True, max_length=20)
    start_price = serializers.DecimalField(max_digits=18, decimal_places=2, required=False)
    reserve_price = serializers.DecimalField(max_digits=18, decimal_places=2, required=False)


class BidWriteSerializer(serializers.Serializer):
    buyer_id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=2)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class BuyerWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    contact = serializers.CharField(required=False, allow_blank=True, max_length=100)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=50)
    deposit_balance = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False)
    partner_id = serializers.IntegerField(required=False, allow_null=True)


class SellerWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    contact = serializers.CharField(required=False, allow_blank=True, max_length=100)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=50)
    partner_id = serializers.IntegerField(required=False, allow_null=True)


class DepositWriteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=18, decimal_places=2)
