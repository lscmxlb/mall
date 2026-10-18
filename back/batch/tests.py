"""系统设置接口权限回归：读接口需 settings:*:view，create 路由不得被 <str:key> 抢占。"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import SystemConfig

User = get_user_model()


class SystemSettingsPermissionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='batch_plain', password='test123')
        self.admin = User.objects.create_superuser(username='batch_admin', password='test123')
        self.client_plain = APIClient()
        self.client_plain.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.user).key}'
        )
        self.client_admin = APIClient()
        self.client_admin.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}'
        )

    def test_read_endpoints_require_permission(self):
        urls = (
            '/api/batch/system-configs/',
            '/api/batch/configs/',
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client_plain.get(url).status_code, 403)
                self.assertEqual(self.client_admin.get(url).status_code, 200)

    def test_system_config_create_route_not_shadowed(self):
        res = self.client_admin.post(
            '/api/batch/system-configs/create/', {'key': 'probe', 'value': '{}'}, format='json'
        )
        self.assertEqual(res.status_code, 201)
        self.assertTrue(SystemConfig.objects.filter(key='probe').exists())
