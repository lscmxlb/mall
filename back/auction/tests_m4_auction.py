"""M4-11 竞价拍卖：英式/密封/荷兰式/结标/API。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import services
from .models import AuctionOffer, AuctionTopic, Bid, Buyer

User = get_user_model()


class AuctionBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('auc_admin', 'a@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('auc_user', 'a2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.buyer1 = services.create_buyer(name='买方甲', deposit_balance=1000)
        cls.buyer2 = services.create_buyer(name='买方乙', deposit_balance=1000)
        cls.seller = services.create_seller(name='卖方丙')

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_topic(self, auction_type='english', start_price=100, reserve_price=0):
        topic = services.create_topic(
            name='钢材拍卖', auction_type=auction_type, seller=self.seller,
            deposit=100, min_increment=10, operator=self.admin)
        offer = services.create_offer(
            topic, name='螺纹钢 100 吨', quantity=100, uom='吨',
            start_price=start_price, reserve_price=reserve_price)
        services.start_topic(topic)
        topic.refresh_from_db()
        return topic, offer


class EnglishAuctionTests(AuctionBase):
    def test_bid_increment_and_close(self):
        topic, offer = self.make_topic()
        services.place_bid(offer, self.buyer1, Decimal('100'))
        with self.assertRaises(ValueError):
            services.place_bid(offer, self.buyer2, Decimal('105'))
        second = services.place_bid(offer, self.buyer2, Decimal('110'))
        self.assertEqual(second.amount, Decimal('110'))
        self.assertEqual(
            Bid.objects.get(buyer=self.buyer1).status, Bid.Status.OUTBID)
        services.close_topic(topic)
        topic.refresh_from_db()
        offer.refresh_from_db()
        self.assertEqual(topic.status, AuctionTopic.Status.CLOSED)
        self.assertEqual(topic.winner, self.buyer2)
        self.assertEqual(topic.winning_amount, Decimal('110'))
        self.assertEqual(offer.status, AuctionOffer.Status.SOLD)
        self.assertEqual(
            Bid.objects.get(pk=second.pk).status, Bid.Status.WON)

    def test_reserve_price_unsold(self):
        topic, offer = self.make_topic(reserve_price=200)
        services.place_bid(offer, self.buyer1, Decimal('150'))
        services.close_topic(topic)
        topic.refresh_from_db()
        offer.refresh_from_db()
        self.assertEqual(offer.status, AuctionOffer.Status.UNSOLD)
        self.assertIsNone(topic.winner)

    def test_bid_below_start(self):
        topic, offer = self.make_topic(start_price=100)
        with self.assertRaises(ValueError):
            services.place_bid(offer, self.buyer1, Decimal('99'))


class SealedAuctionTests(AuctionBase):
    def test_one_bid_per_buyer_and_highest_wins(self):
        topic, offer = self.make_topic(auction_type='sealed')
        services.place_bid(offer, self.buyer1, Decimal('120'))
        with self.assertRaises(ValueError):
            services.place_bid(offer, self.buyer1, Decimal('130'))
        services.place_bid(offer, self.buyer2, Decimal('150'))
        offer.refresh_from_db()
        self.assertEqual(offer.current_price, Decimal('150'))
        services.close_topic(topic)
        topic.refresh_from_db()
        self.assertEqual(topic.winner, self.buyer2)
        self.assertEqual(topic.winning_amount, Decimal('150'))


class DutchAuctionTests(AuctionBase):
    def test_first_bid_at_current_price_wins(self):
        topic, offer = self.make_topic(auction_type='dutch', start_price=200)
        with self.assertRaises(ValueError):
            services.place_bid(offer, self.buyer1, Decimal('180'))
        bid = services.place_bid(offer, self.buyer1, Decimal('200'))
        self.assertEqual(bid.status, Bid.Status.WON)
        topic.refresh_from_db()
        offer.refresh_from_db()
        self.assertEqual(topic.status, AuctionTopic.Status.CLOSED)
        self.assertEqual(topic.winner, self.buyer1)
        self.assertEqual(offer.status, AuctionOffer.Status.SOLD)


class AuctionApiTests(AuctionBase):
    def test_permission_and_flow(self):
        denied = self.api(self.plain_token).get('/api/auction/topics/')
        self.assertEqual(denied.status_code, 403)

        client = self.api()
        buyer = client.post('/api/auction/buyers/create/',
                            {'name': 'API 买方'}, format='json')
        self.assertEqual(buyer.status_code, 201, buyer.data)

        topic = client.post('/api/auction/topics/create/', {
            'name': 'API 拍卖', 'auction_type': 'english', 'min_increment': '5',
            'seller_id': self.seller.id,
        }, format='json')
        self.assertEqual(topic.status_code, 201, topic.data)

        offer = client.post(
            f"/api/auction/topics/{topic.data['id']}/offers/create/",
            {'name': 'API 拍品', 'start_price': '50', 'quantity': '2'},
            format='json')
        self.assertEqual(offer.status_code, 201, offer.data)

        started = client.post(f"/api/auction/topics/{topic.data['id']}/start/")
        self.assertEqual(started.status_code, 200, started.data)

        bid = client.post(f"/api/auction/offers/{offer.data['id']}/bids/", {
            'buyer_id': buyer.data['id'], 'amount': '60',
        }, format='json')
        self.assertEqual(bid.status_code, 201, bid.data)
        self.assertEqual(bid.data['amount'], '60.00')

        closed = client.post(f"/api/auction/topics/{topic.data['id']}/close/")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data['winner'], buyer.data['id'])

        stats = client.get('/api/auction/topics/stats/')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data['closed'], 1)
