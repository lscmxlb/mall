"""M6-4 大宗交易 T4：竞拍场次、标的、保证金、出价、截标与成交转合同。"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from common_doc.models import Currency
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku

from . import services
from .models import (
    Auction,
    AuctionBid,
    AuctionDeposit,
    AuctionLot,
    AuctionResult,
    Deposit,
    TradeContract,
)
from .tests import TradeBase


class AuctionBase(TradeBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.rival = BusinessPartner.objects.create(
            name='竞拍对手', type=BusinessPartner.Type.CUSTOMER,
        )

    def make_auction(self, *, mode='english', start_at=None, end_at=None,
                     deposit_ratio=Decimal('10'), lots=None, **kwargs):
        now = timezone.now()
        return services.create_auction(
            title=kwargs.pop('title', '动力煤竞拍专场'), mode=mode,
            start_at=start_at or now - timedelta(hours=1),
            end_at=end_at or now + timedelta(hours=2),
            currency=self.cny, deposit_ratio=deposit_ratio,
            lots=lots or [{
                'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
                'start_price': Decimal('500'), 'min_increment': Decimal('10'),
                'reserve_price': Decimal('550'),
            }],
            operator=self.admin, **kwargs,
        )

    def paid_deposit(self, lot, partner, amount=None):
        deposit = services.create_auction_deposit(
            lot, partner=partner, amount=amount, operator=self.admin,
        )
        return services.pay_auction_deposit(deposit)

    def bid(self, lot, partner, price, qty=None):
        return services.place_bid(
            lot, partner=partner, price=Decimal(price), qty=qty,
            operator=self.admin,
        )


class AuctionSetupTest(AuctionBase):
    def test_create_auction_and_lot(self):
        auction = self.make_auction()
        self.assertTrue(auction.code.startswith('AU'))
        lot = auction.lots.get()
        self.assertEqual(lot.qty_base, Decimal('100.0000'))
        self.assertEqual(lot.status, AuctionLot.Status.DRAFT)
        self.assertEqual(services.auction_lot_deposit(lot), Decimal('5000.0000'))
        self.assertEqual(auction.status, Auction.Status.DRAFT)

    def test_lot_deposit_override(self):
        auction = self.make_auction(lots=[{
            'sku': self.sku, 'qty': Decimal('20'), 'uom': self.kg,
            'start_price': Decimal('500'), 'deposit_amount': Decimal('999'),
        }])
        self.assertEqual(
            services.auction_lot_deposit(auction.lots.get()), Decimal('999.0000'),
        )

    def test_validation_end_before_start_and_empty_lots(self):
        now = timezone.now()
        with self.assertRaisesMessage(ValueError, '截止时间必须晚于开始时间'):
            self.make_auction(start_at=now + timedelta(hours=1), end_at=now)
        with self.assertRaisesMessage(ValueError, '至少需要一个标的'):
            services.create_auction(
                title='空场次', start_at=now, end_at=now + timedelta(hours=1),
                currency=self.cny, lots=[], operator=self.admin,
            )

    def test_lot_constraints(self):
        with self.assertRaisesMessage(ValueError, '起拍价必须大于 0'):
            self.make_auction(lots=[{
                'sku': self.sku, 'qty': Decimal('10'), 'start_price': 0,
            }])
        with self.assertRaisesMessage(ValueError, '一口价不能低于起拍价'):
            self.make_auction(lots=[{
                'sku': self.sku, 'qty': Decimal('10'),
                'start_price': Decimal('500'), 'buy_now_price': Decimal('400'),
            }])
        with self.assertRaisesMessage(ValueError, '保留价不能低于起拍价'):
            self.make_auction(lots=[{
                'sku': self.sku, 'qty': Decimal('10'),
                'start_price': Decimal('500'), 'reserve_price': Decimal('400'),
            }])

    def test_edit_only_draft_and_publish_requires_lot(self):
        auction = self.make_auction()
        services.update_auction(auction, title='改名专场')
        auction.refresh_from_db()
        self.assertEqual(auction.title, '改名专场')
        services.publish_auction(auction)
        with self.assertRaisesMessage(ValueError, '只有草稿场次可以修改'):
            services.update_auction(auction, title='再改')

        empty = services.create_auction(
            title='无标的', start_at=timezone.now(),
            end_at=timezone.now() + timedelta(hours=1), currency=self.cny,
            lots=[{'sku': self.sku, 'qty': 1, 'start_price': 1}],
            operator=self.admin,
        )
        empty.lots.all().delete()
        with self.assertRaisesMessage(ValueError, '至少需要一个标的'):
            services.publish_auction(empty)


class AuctionDepositTest(AuctionBase):
    def setUp(self):
        self.auction = self.make_auction()
        services.publish_auction(self.auction)
        self.lot = self.auction.lots.get()

    def test_register_and_pay_default_amount(self):
        deposit = services.create_auction_deposit(
            self.lot, partner=self.customer, operator=self.admin,
        )
        self.assertEqual(deposit.amount, Decimal('5000.0000'))
        self.assertEqual(deposit.status, AuctionDeposit.Status.PENDING)
        deposit = services.pay_auction_deposit(deposit)
        self.assertEqual(deposit.status, AuctionDeposit.Status.PAID)
        self.assertIsNotNone(deposit.paid_at)
        with self.assertRaisesMessage(ValueError, '已登记此标的保证金'):
            services.create_auction_deposit(
                self.lot, partner=self.customer, operator=self.admin,
            )

    def test_deposit_required_before_bid(self):
        with self.assertRaisesMessage(ValueError, '请先缴纳该标的保证金'):
            self.bid(self.lot, self.customer, '500')

    def test_refund_and_forfeit_state_guards(self):
        deposit = self.paid_deposit(self.lot, self.customer)
        refunded = services.refund_auction_deposit(deposit)
        self.assertEqual(refunded.status, AuctionDeposit.Status.REFUNDED)
        self.assertIsNotNone(refunded.refunded_at)
        with self.assertRaisesMessage(ValueError, '只有已缴纳的保证金可以退还'):
            services.refund_auction_deposit(refunded)

        other = self.paid_deposit(self.lot, self.rival)
        forfeited = services.forfeit_auction_deposit(other)
        self.assertEqual(forfeited.status, AuctionDeposit.Status.FORFEITED)
        with self.assertRaisesMessage(ValueError, '只有已缴纳的保证金可以没收'):
            services.forfeit_auction_deposit(forfeited)

    def test_zero_ratio_skips_deposit(self):
        auction = self.make_auction(deposit_ratio=Decimal('0'))
        services.publish_auction(auction)
        lot = auction.lots.get()
        bid = self.bid(lot, self.customer, '560')
        self.assertIsNone(bid.deposit)


class EnglishAuctionTest(AuctionBase):
    def setUp(self):
        self.auction = self.make_auction()
        services.publish_auction(self.auction)
        self.lot = self.auction.lots.get()
        self.paid_deposit(self.lot, self.customer)
        self.paid_deposit(self.lot, self.rival)

    def test_bid_rules_and_outbid(self):
        with self.assertRaisesMessage(ValueError, '不得低于起拍价'):
            self.bid(self.lot, self.customer, '480')
        first = self.bid(self.lot, self.customer, '500')
        self.assertEqual(self.auction.lots.get().status, AuctionLot.Status.ACTIVE)
        self.auction.refresh_from_db()
        self.assertEqual(self.auction.status, Auction.Status.BIDDING)
        with self.assertRaisesMessage(ValueError, '报价至少为 510'):
            self.bid(self.lot, self.rival, '509')
        second = self.bid(self.lot, self.rival, '520')
        first.refresh_from_db()
        self.assertEqual(first.status, AuctionBid.Status.OUTBID)
        self.assertEqual(second.status, AuctionBid.Status.VALID)
        second = self.bid(self.lot, self.customer, '530')
        self.assertEqual(second.price, Decimal('530.000000'))
        self.assertEqual(self.lot.bids.filter(status=AuctionBid.Status.OUTBID).count(), 2)

    def test_qty_must_equal_lot(self):
        with self.assertRaisesMessage(ValueError, '按整标出价'):
            self.bid(self.lot, self.customer, '500', qty=Decimal('50'))

    def test_extension_when_bid_within_window(self):
        self.auction.end_at = timezone.now() + timedelta(minutes=1)
        self.auction.save(update_fields=['end_at'])
        original_end = self.auction.end_at
        self.bid(self.lot, self.customer, '500')
        self.auction.refresh_from_db()
        self.assertEqual(
            self.auction.end_at, original_end + timedelta(minutes=3),
        )

    def test_buy_now_closes_lot(self):
        auction = self.make_auction(lots=[{
            'sku': self.sku, 'qty': Decimal('100'), 'uom': self.kg,
            'start_price': Decimal('500'), 'min_increment': Decimal('10'),
            'buy_now_price': Decimal('600'), 'reserve_price': Decimal('550'),
        }])
        services.publish_auction(auction)
        lot = auction.lots.get()
        self.paid_deposit(lot, self.customer)
        bid = self.bid(lot, self.customer, '620')
        self.assertEqual(bid.price, Decimal('600.000000'))
        lot.refresh_from_db()
        self.assertEqual(lot.status, AuctionLot.Status.SOLD)
        self.assertEqual(lot.result.winner, self.customer)
        self.assertEqual(lot.result.deal_price, Decimal('600.000000'))

    def test_bid_after_end_rejected(self):
        self.auction.end_at = timezone.now() - timedelta(seconds=1)
        self.auction.save(update_fields=['end_at'])
        with self.assertRaisesMessage(ValueError, '已截止'):
            self.bid(self.lot, self.customer, '500')


class SealedAuctionTest(AuctionBase):
    def setUp(self):
        self.auction = self.make_auction(mode='sealed')
        services.publish_auction(self.auction)
        self.lot = self.auction.lots.get()
        self.paid_deposit(self.lot, self.customer)
        self.paid_deposit(self.lot, self.rival)

    def test_sealed_single_bid_and_highest_wins(self):
        self.bid(self.lot, self.customer, '560')
        with self.assertRaisesMessage(ValueError, '仅可出价一次'):
            self.bid(self.lot, self.customer, '570')
        self.bid(self.lot, self.rival, '580')
        services.close_auction(self.auction)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.status, AuctionLot.Status.SOLD)
        self.assertEqual(self.lot.result.winner, self.rival)
        self.assertEqual(self.lot.result.deal_price, Decimal('580.000000'))


class AuctionCloseAwardTest(AuctionBase):
    def test_reserve_price_unsold(self):
        auction = self.make_auction()
        services.publish_auction(auction)
        lot = auction.lots.get()
        self.paid_deposit(lot, self.customer)
        self.bid(lot, self.customer, '540')
        services.close_auction(auction)
        lot.refresh_from_db()
        auction.refresh_from_db()
        self.assertEqual(lot.status, AuctionLot.Status.UNSOLD)
        self.assertEqual(auction.status, Auction.Status.CLOSED)
        self.assertFalse(AuctionResult.objects.filter(lot=lot).exists())

    def test_award_generates_contract_and_converts_deposit(self):
        auction = self.make_auction()
        services.publish_auction(auction)
        lot = auction.lots.get()
        deposit = self.paid_deposit(lot, self.customer)
        self.bid(lot, self.customer, '600')
        services.close_auction(auction)
        auction = services.award_auction(auction, operator=self.admin)
        auction.refresh_from_db()
        self.assertEqual(auction.status, Auction.Status.AWARDED)
        result = AuctionResult.objects.get(lot=lot)
        self.assertEqual(result.status, AuctionResult.Status.AWARDED)
        self.assertIsNotNone(result.awarded_at)
        contract = result.contract
        self.assertEqual(contract.contract_type, TradeContract.ContractType.AUCTION)
        self.assertEqual(contract.status, TradeContract.Status.DRAFT)
        self.assertEqual(contract.total_qty, Decimal('100.0000'))
        line = contract.lines.get()
        self.assertEqual(line.fixed_price, Decimal('600.000000'))
        self.assertEqual(contract.total_amount, Decimal('60000.0000'))
        self.assertTrue(contract.deposit_required)
        self.assertEqual(contract.deposit_amount, Decimal('5000.0000'))
        deposit.refresh_from_db()
        self.assertEqual(deposit.status, AuctionDeposit.Status.CONVERTED)
        trade_deposit = Deposit.objects.get(contract=contract)
        self.assertEqual(trade_deposit.status, Deposit.Status.RECEIVED)
        self.assertEqual(trade_deposit.amount, Decimal('5000.0000'))
        with self.assertRaisesMessage(ValueError, '只有已截标'):
            services.award_auction(auction)

    def test_award_requires_winner_result(self):
        auction = self.make_auction()
        services.publish_auction(auction)
        services.close_auction(auction)
        with self.assertRaisesMessage(ValueError, '没有可授标'):
            services.award_auction(auction)

    def test_cancel_refunds_paid_deposits(self):
        auction = self.make_auction()
        services.publish_auction(auction)
        lot = auction.lots.get()
        deposit = self.paid_deposit(lot, self.customer)
        services.cancel_auction(auction)
        auction.refresh_from_db()
        lot.refresh_from_db()
        deposit.refresh_from_db()
        self.assertEqual(auction.status, Auction.Status.CANCELLED)
        self.assertEqual(lot.status, AuctionLot.Status.CANCELLED)
        self.assertEqual(deposit.status, AuctionDeposit.Status.REFUNDED)
        self.assertIsNotNone(deposit.refunded_at)


class AuctionApiTest(AuctionBase):
    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def test_anonymous_and_plain_user_blocked(self):
        anon = APIClient().get('/api/trade/auctions/')
        self.assertEqual(anon.status_code, 401)
        plain = APIClient()
        plain.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        self.assertEqual(plain.get('/api/trade/auctions/').status_code, 403)

    def test_meta_contains_auction_dictionaries(self):
        response = self.client.get('/api/trade/meta/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('auction_modes', response.data)
        self.assertIn('auction_statuses', response.data)
        self.assertIn('auction_deposit_statuses', response.data)

    def flow_payload(self):
        now = timezone.now()
        return {
            'title': 'API 竞拍专场',
            'mode': 'english',
            'start_at': (now - timedelta(hours=1)).isoformat(),
            'end_at': (now + timedelta(hours=2)).isoformat(),
            'currency_id': self.cny.pk,
            'deposit_ratio': '10',
            'lots': [{
                'sku_id': self.sku.pk, 'qty': '100', 'uom_id': self.kg.pk,
                'start_price': '500', 'min_increment': '10',
                'reserve_price': '550',
            }],
        }

    def test_full_auction_flow_via_api(self):
        created = self.client.post('/api/trade/auctions/', self.flow_payload(),
                                   format='json')
        self.assertEqual(created.status_code, 201, created.data)
        auction_id = created.data['id']
        lot_id = created.data['lots'][0]['id']

        published = self.client.post(
            f'/api/trade/auctions/{auction_id}/publish/', {}, format='json',
        )
        self.assertEqual(published.status_code, 200, published.data)

        deposit = self.client.post(
            f'/api/trade/auctions/{auction_id}/deposits/',
            {'lot_id': lot_id, 'partner_id': self.customer.pk}, format='json',
        )
        self.assertEqual(deposit.status_code, 201, deposit.data)
        paid = self.client.post(
            f"/api/trade/auction-deposits/{deposit.data['id']}/pay/", {},
            format='json',
        )
        self.assertEqual(paid.status_code, 200, paid.data)
        self.assertEqual(paid.data['status'], 'paid')

        bid = self.client.post(
            f'/api/trade/auction-lots/{lot_id}/bids/',
            {'partner_id': self.customer.pk, 'price': '600'}, format='json',
        )
        self.assertEqual(bid.status_code, 201, bid.data)

        closed = self.client.post(
            f'/api/trade/auctions/{auction_id}/close/', {}, format='json',
        )
        self.assertEqual(closed.status_code, 200, closed.data)
        awarded = self.client.post(
            f'/api/trade/auctions/{auction_id}/award/', {}, format='json',
        )
        self.assertEqual(awarded.status_code, 200, awarded.data)
        self.assertEqual(awarded.data['status'], 'awarded')
        results = self.client.get(f'/api/trade/auctions/{auction_id}/results/')
        self.assertEqual(results.status_code, 200)
        self.assertEqual(len(results.data), 1)
        self.assertIsNotNone(results.data[0]['contract_no'])

    def test_bid_without_deposit_via_api(self):
        created = self.client.post('/api/trade/auctions/', self.flow_payload(),
                                   format='json')
        auction_id = created.data['id']
        lot_id = created.data['lots'][0]['id']
        self.client.post(f'/api/trade/auctions/{auction_id}/publish/', {},
                         format='json')
        response = self.client.post(
            f'/api/trade/auction-lots/{lot_id}/bids/',
            {'partner_id': self.customer.pk, 'price': '600'}, format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('保证金', str(response.data))

    def test_lot_creation_endpoint(self):
        created = self.client.post('/api/trade/auctions/', self.flow_payload(),
                                   format='json')
        auction_id = created.data['id']
        response = self.client.post(
            f'/api/trade/auctions/{auction_id}/lots/',
            {'sku_id': self.sku.pk, 'qty': '50', 'uom_id': self.kg.pk,
             'start_price': '480', 'min_increment': '5'},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['line_no'], 2)
        listing = self.client.get(f'/api/trade/auctions/{auction_id}/lots/')
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 2)