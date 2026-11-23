import hashlib

from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase


class LegacyPasswordTests(TestCase):
    def test_unsalted_md5_login_and_upgrade(self):
        User = get_user_model()
        legacy = hashlib.md5(b'legacy-pass').hexdigest()
        user = User.objects.create(username='legacy-md5', password=legacy)

        self.assertTrue(user.check_password('legacy-pass'))
        user.refresh_from_db()
        self.assertNotEqual(user.password, legacy)
        self.assertEqual(authenticate(username='legacy-md5', password='legacy-pass'), user)