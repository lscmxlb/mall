from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from . import services
from .models import CardStatus, StoredCard, StoredCardFace

User = get_user_model()


class StoredCardServiceTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='staff', password='x', is_staff=True)
        self.owner = User.objects.create_user(username='owner', password='x')
        self.customer = User.objects.create_user(username='customer', password='x')
        self.other = User.objects.create_user(username='other', password='x')
        self.face = StoredCardFace.objects.create(
            name='100元卡', face_value=Decimal('100.00'), sale_price=Decimal('90.00'),
            reward_ratio=Decimal('25.00'), status=1,
        )

    def test_offline_batch_enable_and_redeem_reward(self):
        batch, issued = services.create_batch(
            self.face, 2, owner=self.owner, owner_name='杨东', division_uid=12,
        )
        self.assertEqual(len(issued), 2)
        self.assertEqual(len(issued[0]['key']), 12)
        self.assertEqual(batch.cards.count(), 2)
        services.enable_batch(batch, operator=self.staff)
        batch.refresh_from_db()
        self.assertEqual(batch.enabled_status, 1)
        self.assertIsNotNone(batch.expire_time)

        target = issued[0]
        card, reward, created = services.redeem_card(
            card_no=target['card_no'], key=target['key'], user=self.customer,
        )
        self.assertTrue(created)
        self.assertEqual(card.status, CardStatus.REDEEMED)
        self.assertEqual(reward.reward_amount, Decimal('25.00'))
        self.assertEqual(reward.owner, self.owner)

        again, again_reward, created_again = services.redeem_card(
            card_no=target['card_no'], user=self.customer,
        )
        self.assertFalse(created_again)
        self.assertEqual(again_reward.reward_amount, Decimal('25.00'))
        self.assertEqual(again.pk, card.pk)

        with self.assertRaises(ValueError):
            services.redeem_card(card_no=target['card_no'], user=self.other)

    def test_online_card_idempotent_and_expiry(self):
        card, created = services.issue_online_card(self.face, 501, self.customer)
        self.assertTrue(created)
        self.assertIsNotNone(card.expire_time)
        same, created_again = services.issue_online_card(self.face, 501, self.customer)
        self.assertFalse(created_again)
        self.assertEqual(same.pk, card.pk)
        self.assertEqual(StoredCard.objects.count(), 1)

        future = timezone.now() + timedelta(days=400)
        self.assertEqual(services.expire_cards(now=future), 1)
        card.refresh_from_db()
        self.assertEqual(card.status, CardStatus.EXPIRED)
        with self.assertRaises(ValueError):
            services.redeem_card(card_no=card.card_no, user=self.customer)

    def test_void_batch_and_card(self):
        batch, issued = services.create_batch(self.face, 1, owner=self.owner)
        services.enable_batch(batch)
        services.void_batch(batch, operator=self.staff, remark='批次作废')
        card = StoredCard.objects.get(card_no=issued[0]['card_no'])
        self.assertEqual(card.status, CardStatus.VOID)
        with self.assertRaises(ValueError):
            services.redeem_card(card_no=card.card_no, user=self.customer)

    def test_card_key_encrypted_and_hash_lookup(self):
        batch, issued = services.create_batch(self.face, 1, owner=self.owner)
        card = StoredCard.objects.get(card_no=issued[0]['card_no'])
        self.assertNotIn(issued[0]['key'], card.key_cipher)
        self.assertEqual(services.decrypt_key(card.key_cipher), issued[0]['key'])
        self.assertEqual(services.hash_key(issued[0]['key']), card.key_hash)
        self.assertEqual(card.key_mask, f"****{issued[0]['key'][-4:]}")
        services.enable_batch(batch)
        redeemed, reward, created = services.redeem_card(key=issued[0]['key'], user=self.customer)
        self.assertTrue(created)
        self.assertEqual(redeemed.pk, card.pk)
        self.assertEqual(reward.reward_amount, Decimal('25.00'))

    def test_member_card_batch_and_redeem(self):
        now = timezone.now()
        batch, passwords = services.create_member_batch(
            '体验卡', 2, use_start_time=now - timedelta(hours=1),
            use_end_time=now + timedelta(days=7), status=1,
        )
        cards = list(batch.cards.order_by('id'))
        self.assertEqual(len(passwords), 2)
        card, created = services.redeem_member_card(cards[0].card_number, passwords[0], self.customer)
        self.assertTrue(created)
        self.assertEqual(card.status, 1)
        same, created_again = services.redeem_member_card(cards[0].card_number, passwords[0], self.customer)
        self.assertFalse(created_again)
        self.assertEqual(same.pk, card.pk)
        with self.assertRaises(ValueError):
            services.redeem_member_card(cards[1].card_number, 'WRONGPASSWORD', self.customer)