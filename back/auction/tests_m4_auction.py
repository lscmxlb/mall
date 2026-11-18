"""M4-11 竞价拍卖：英式/密封/荷兰式/保证金/结标/开关/API。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import services
from .models import AuctionHold, AuctionOffer, AuctionTopic, Bid, Buyer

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


class DepositTests(AuctionBase):
    def test_freeze_forfeit_and_release_on_close(self):
        topic, offer = self.make_topic()
        services.place_bid(offer, self.buyer1, Decimal('100'))
        services.place_bid(offer, self.buyer2, Decimal('110'))
        self.buyer1.refresh_from_db()
        self.buyer2.refresh_from_db()
        self.assertEqual(self.buyer1.deposit_balance, Decimal('900.00'))
        self.assertEqual(services.held_amount(self.buyer1), Decimal('100.00'))
        self.assertEqual(services.available_balance(self.buyer1), Decimal('800.00'))
        self.assertEqual(
            AuctionHold.objects.get(topic=topic, buyer=self.buyer1).status,
            AuctionHold.Status.HELD)

        services.close_topic(topic)
        self.buyer1.refresh_from_db()
        self.buyer2.refresh_from_db()
        self.assertEqual(self.buyer1.deposit_balance, Decimal('1000.00'))
        self.assertEqual(self.buyer2.deposit_balance, Decimal('900.00'))
        self.assertEqual(
            AuctionHold.objects.get(topic=topic, buyer=self.buyer1).status,
            AuctionHold.Status.RELEASED)
        self.assertEqual(
            AuctionHold.objects.get(topic=topic, buyer=self.buyer2).status,
            AuctionHold.Status.FORFEITED)
        self.assertEqual(services.held_amount(self.buyer1), Decimal('0.00'))

    def test_cancel_releases_all_holds(self):
        topic, offer = self.make_topic()
        services.place_bid(offer, self.buyer1, Decimal('100'))
        services.cancel_topic(topic, '流拍')
        self.buyer1.refresh_from_db()
        self.assertEqual(self.buyer1.deposit_balance, Decimal('1000.00'))
        self.assertEqual(
            AuctionHold.objects.get(topic=topic, buyer=self.buyer1).status,
            AuctionHold.Status.RELEASED)

    def test_insufficient_deposit_rejects_bid(self):
        poor = services.create_buyer(name='余额不足买方', deposit_balance=50)
        topic, offer = self.make_topic()
        with self.assertRaisesMessage(ValueError, '保证金余额不足'):
            services.place_bid(offer, poor, Decimal('100'))
        self.assertFalse(Bid.objects.filter(offer=offer).exists())
        self.assertFalse(AuctionHold.objects.filter(topic=topic, buyer=poor).exists())

    def test_adjust_deposit_guards_held_amount(self):
        buyer = services.create_buyer(name='充值买方', deposit_balance=0)
        services.adjust_deposit(buyer, Decimal('500'))
        buyer.refresh_from_db()
        self.assertEqual(buyer.deposit_balance, Decimal('500.00'))
        services.adjust_deposit(buyer, Decimal('-100'))
        buyer.refresh_from_db()
        self.assertEqual(buyer.deposit_balance, Decimal('400.00'))
        with self.assertRaisesMessage(ValueError, '保证金余额不足'):
            services.adjust_deposit(buyer, Decimal('-500'))
        topic, offer = self.make_topic()
        services.place_bid(offer, buyer, Decimal('100'))
        buyer.refresh_from_db()
        self.assertEqual(buyer.deposit_balance, Decimal('300.00'))
        with self.assertRaisesMessage(ValueError, '提取后余额小于冻结保证金'):
            services.adjust_deposit(buyer, Decimal('-250'))

    @override_settings(AUCTION_ENABLED=False)
    def test_module_switch_disables_writes(self):
        with self.assertRaisesMessage(ValueError, '竞价拍卖模块未启用'):
            services.create_topic(name='关闭期场次')
        stats = services.topic_stats()
        self.assertFalse(stats['enabled'])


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

        deposit = client.post(
            f"/api/auction/buyers/{buyer.data['id']}/deposit/",
            {'amount': '500'}, format='json')
        self.assertEqual(deposit.status_code, 200, deposit.data)
        self.assertEqual(deposit.data['deposit_balance'], '500.00')
        self.assertEqual(deposit.data['available_balance'], '500.00')

        bid = client.post(f"/api/auction/offers/{offer.data['id']}/bids/", {
            'buyer_id': buyer.data['id'], 'amount': '60',
        }, format='json')
        self.assertEqual(bid.status_code, 201, bid.data)
        self.assertEqual(bid.data['amount'], '60.00')

        holds = client.get(f"/api/auction/buyers/{buyer.data['id']}/holds/")
        self.assertEqual(holds.status_code, 200)
        self.assertEqual(holds.data['count'], 0)

        client.post('/api/auction/topics/create/', {
            'name': 'API 保证金拍卖', 'deposit': '100', 'min_increment': '5',
        }, format='json')
        deposit_topic = AuctionTopic.objects.get(name='API 保证金拍卖')
        services.create_offer(deposit_topic, name='保证金拍品', start_price=10)
        services.start_topic(deposit_topic)
        client.post(
            f"/api/auction/offers/{deposit_topic.offers.first().pk}/bids/",
            {'buyer_id': buyer.data['id'], 'amount': '10'}, format='json')
        holds = client.get(f"/api/auction/buyers/{buyer.data['id']}/holds/")
        self.assertEqual(holds.data['count'], 1)
        self.assertEqual(holds.data['results'][0]['status'], 'held')
        client.post(f"/api/auction/topics/{deposit_topic.pk}/cancel/")
        holds = client.get(f"/api/auction/buyers/{buyer.data['id']}/holds/")
        self.assertEqual(holds.data['results'][0]['status'], 'released')

        closed = client.post(f"/api/auction/topics/{topic.data['id']}/close/")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data['winner'], buyer.data['id'])

        stats = client.get('/api/auction/topics/stats/')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data['closed'], 1)
