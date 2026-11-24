import hashlib
import json

from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase

from authentication.models import LoginAlias


class LegacyPasswordTests(TestCase):
    def test_unsalted_md5_login_and_upgrade(self):
        User = get_user_model()
        legacy = hashlib.md5(b'legacy-pass').hexdigest()
        user = User.objects.create(username='legacy-md5', password=legacy)

        self.assertTrue(user.check_password('legacy-pass'))
        user.refresh_from_db()
        self.assertNotEqual(user.password, legacy)
        self.assertEqual(authenticate(username='legacy-md5', password='legacy-pass'), user)

    def test_legacy_bcrypt_login_and_upgrade(self):
        User = get_user_model()
        digest = '$2y$10$yGrx4Ld5x8hWiQt0RV1eP.2cMDyE6sssgy8VJM0xB.XWOtCYLmodC'
        user = User.objects.create(
            username='legacy-bcrypt', password=f'bcrypt_legacy${digest}',
        )

        self.assertTrue(user.check_password('admin123'))
        user.refresh_from_db()
        self.assertFalse(user.password.startswith('bcrypt_legacy$'))
        self.assertEqual(authenticate(username='legacy-bcrypt', password='admin123'), user)

    def test_login_with_legacy_account_alias(self):
        User = get_user_model()
        user = User.objects.create_user(username='13600000000', password='legacy-pass')
        LoginAlias.objects.create(user=user, alias='15138100002', source='legacy')

        response = self.client.post(
            '/api/auth/login/',
            data=json.dumps({'username': '15138100002', 'password': 'legacy-pass'}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['id'], user.pk)