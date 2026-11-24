"""账号 CRUD 读写真实账号表（BUG-010）。

原 `/api/users/` 读写 `users.User`（`users_user` 遗留空表），导致后台「用户管理」恒为空、
注册账号进不了登录体系、且端点无任何权限校验。
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class AccountCrudTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='acc_admin', password='Aa123456', is_staff=True, is_superuser=True,
            first_name='超管', email='admin@example.com'
        )
        self.buyer = User.objects.create_user(username='acc_buyer', password='Bb123456')
        self.client = APIClient()

    def test_list_returns_real_accounts_for_admin(self):
        self.client.force_login(self.admin)
        resp = self.client.get('/api/users/')
        self.assertEqual(resp.status_code, 200)
        names = [u['username'] for u in resp.data]
        self.assertIn('acc_admin', names)
        self.assertIn('acc_buyer', names)
        # 前端 Users.tsx 依赖的列名必须都在
        for key in ('id', 'username', 'name', 'email', 'phone', 'is_active', 'role_name'):
            self.assertIn(key, resp.data[0])

    def test_non_admin_only_sees_self(self):
        self.client.force_login(self.buyer)
        resp = self.client.get('/api/users/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([u['username'] for u in resp.data], ['acc_buyer'])

    def test_register_creates_loginable_account(self):
        resp = self.client.post('/api/users/create/', {
            'username': 'acc_new', 'password': 'Nn123456', 'name': '新买家',
            'email': 'new@example.com', 'phone': '13800000000',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        created = User.objects.get(username='acc_new')
        self.assertFalse(created.is_staff)
        self.assertTrue(created.check_password('Nn123456'))
        self.assertEqual(resp.data['name'], '新买家')
        self.assertEqual(resp.data['phone'], '13800000000')
        # 注册返回的 id 必须能在真实账号表里查到（原缺陷：写进遗留空表）
        self.assertEqual(created.pk, resp.data['id'])

    def test_update_maps_name_and_phone(self):
        self.client.force_login(self.admin)
        resp = self.client.put(f'/api/users/{self.buyer.pk}/update/', {
            'name': '张三', 'phone': '13900001111', 'email': 'z@e.com',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.first_name, '张三')
        self.assertEqual(self.buyer.email, 'z@e.com')
        self.assertEqual(self.buyer.admin_profile.phone, '13900001111')

    def test_self_cannot_escalate(self):
        self.client.force_login(self.buyer)
        resp = self.client.patch(f"/api/users/{self.buyer.pk}/update/", {
            'is_staff': True, 'is_superuser': True,
        }, format='json')
        self.assertEqual(resp.status_code, 200)
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_staff)
        self.assertFalse(self.buyer.is_superuser)

    def test_cannot_delete_self_and_stranger_cannot_delete(self):
        self.client.force_login(self.admin)
        resp = self.client.delete(f'/api/users/{self.admin.pk}/delete/')
        self.assertEqual(resp.status_code, 400)
        self.client.force_login(self.buyer)
        resp = self.client.delete(f'/api/users/{self.admin.pk}/delete/')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_customer_group_writes_customer_profile(self):
        from users.models import CustomerGroup, CustomerProfile

        group = CustomerGroup.objects.create(name='政企A', code='ent-a')
        self.client.force_login(self.admin)
        resp = self.client.patch(
            f'/api/users/{self.buyer.pk}/update/', {'customer_group': group.pk}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['customer_group'], group.pk)
        self.assertEqual(resp.data['customer_group_name'], '政企A')
        self.assertTrue(
            CustomerProfile.objects.filter(user=self.buyer, customer_group=group).exists(),
        )
