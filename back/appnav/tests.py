from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import AppCenterNav, AppHomeNav, AppTabbar


class AppNavPublicApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        AppTabbar.objects.all().delete()
        AppHomeNav.objects.all().delete()
        AppCenterNav.objects.all().delete()
        AppTabbar.objects.create(name='首页', icon='🏠', target_path='/pages/index/index', sort_order=1)
        AppTabbar.objects.create(
            name='隐藏项', icon='x', target_path='/pages/category/index', is_active=False,
        )
        AppHomeNav.objects.create(nav_name='推荐', icon='🔥', target_path='/pages/product/list')
        AppCenterNav.objects.create(
            nav_name='订单', icon='📋', target_path='/pages/order/list', need_login=True,
        )

    def test_tabbar_list_is_public_and_only_active(self):
        response = self.client.get('/api/appnav/tabbar/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['name'], '首页')

    def test_home_and_center_lists_are_public(self):
        home = self.client.get('/api/appnav/home/')
        center = self.client.get('/api/appnav/center/')
        self.assertEqual(home.status_code, 200)
        self.assertEqual(center.status_code, 200)
        self.assertEqual(home.data['results'][0]['nav_name'], '推荐')
        self.assertTrue(center.data['results'][0]['need_login'])

    def test_legacy_double_nested_path_is_gone(self):
        response = self.client.get('/api/appnav/appnav/tabbar/')
        self.assertNotIn(response.status_code, (200, 201))


class AppNavAdminApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.superuser = get_user_model().objects.create_superuser(
            username='appnav_admin', password='x', email='appnav@example.com',
        )
        self.user = get_user_model().objects.create_user(
            username='appnav_plain', password='x',
        )
        self.super_token = Token.objects.create(user=self.superuser)
        self.user_token = Token.objects.create(user=self.user)

    def authenticate(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_admin_requires_authentication(self):
        response = self.client.get('/api/appnav/admin/tabbar/')
        self.assertEqual(response.status_code, 401)

    def test_admin_requires_permission(self):
        self.authenticate(self.user_token)
        response = self.client.get('/api/appnav/admin/tabbar/')
        self.assertEqual(response.status_code, 403)

    def test_admin_crud_flow(self):
        self.authenticate(self.super_token)
        created = self.client.post(
            '/api/appnav/admin/home/create/',
            {'nav_name': '新品', 'icon': '🆕', 'target_type': 'page', 'target_path': '/pages/product/list'},
            format='json',
        )
        self.assertEqual(created.status_code, 201)
        item_id = created.data['id']

        updated = self.client.put(
            f'/api/appnav/admin/home/{item_id}/update/',
            {'is_active': False, 'sort_order': 9},
            format='json',
        )
        self.assertEqual(updated.status_code, 200)
        self.assertFalse(updated.data['is_active'])
        self.assertEqual(updated.data['sort_order'], 9)

        listing = self.client.get('/api/appnav/admin/home/')
        self.assertEqual(listing.status_code, 200)
        self.assertIn(item_id, [row['id'] for row in listing.data['results']])

        deleted = self.client.delete(f'/api/appnav/admin/home/{item_id}/delete/')
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(AppHomeNav.objects.filter(id=item_id).exists())

    def test_admin_validates_required_fields(self):
        self.authenticate(self.super_token)
        response = self.client.post('/api/appnav/admin/tabbar/create/', {}, format='json')
        self.assertEqual(response.status_code, 400)
