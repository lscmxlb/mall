from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from users.models_p3 import Language, Translation, TranslationKey

User = get_user_model()


def _client(user=None):
    client = APIClient()
    if user is not None:
        client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=user).key}')
    return client


class I18nPublicApiTests(TestCase):
    def test_languages_public(self):
        response = self.client.get('/api/i18n/languages/')
        self.assertEqual(response.status_code, 200)
        codes = [item['code'] for item in response.data['results']]
        self.assertIn('zh-CN', codes)
        self.assertIn('en-US', codes)

    def test_messages_public_returns_seeded_dictionary(self):
        response = self.client.get('/api/i18n/messages/en-US/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['locale'], 'en-US')
        self.assertEqual(response.data['messages'].get('首页'), 'Home')
        self.assertEqual(response.data['messages'].get('管理后台'), 'Admin console')

    def test_messages_unknown_locale(self):
        response = self.client.get('/api/i18n/messages/xx-XX/')
        self.assertEqual(response.status_code, 404)

    def test_inactive_language_is_hidden(self):
        language = Language.objects.get(code='en-US')
        language.is_active = False
        language.save()
        try:
            languages = self.client.get('/api/i18n/languages/')
            codes = [item['code'] for item in languages.data['results']]
            self.assertNotIn('en-US', codes)
            self.assertEqual(self.client.get('/api/i18n/messages/en-US/').status_code, 404)
        finally:
            language.is_active = True
            language.save()


class I18nAdminApiTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='i18n_admin', password='Admin@12345', email='i18n@example.com',
        )
        self.regular = User.objects.create_user(
            username='i18n_user', password='User@12345',
        )

    def test_admin_requires_authentication(self):
        response = APIClient().get('/api/i18n/admin/languages/')
        self.assertIn(response.status_code, (401, 403))

    def test_admin_requires_permission(self):
        response = _client(self.regular).get('/api/i18n/admin/languages/')
        self.assertEqual(response.status_code, 403)

    def test_language_crud_and_default_switch(self):
        client = _client(self.admin)
        created = client.post('/api/i18n/admin/languages/create/', {
            'code': 'ja-JP', 'name': '日本語', 'sort_order': 20,
        }, format='json')
        self.assertEqual(created.status_code, 201)
        self.assertFalse(created.data['is_default'])

        updated = client.patch(f'/api/i18n/admin/languages/{created.data["id"]}/', {
            'is_default': True,
        }, format='json')
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(updated.data['is_default'])
        self.assertFalse(Language.objects.get(code='zh-CN').is_default)

        blocked = client.delete(f'/api/i18n/admin/languages/{created.data["id"]}/delete/')
        self.assertEqual(blocked.status_code, 400)

        client.patch('/api/i18n/admin/languages/%d/' % Language.objects.get(code='zh-CN').id, {
            'is_default': True,
        }, format='json')
        client.patch(f'/api/i18n/admin/languages/{created.data["id"]}/', {
            'is_active': False,
        }, format='json')
        deleted = client.delete(f'/api/i18n/admin/languages/{created.data["id"]}/delete/')
        self.assertEqual(deleted.status_code, 200)

    def test_duplicate_language_code_rejected(self):
        response = _client(self.admin).post('/api/i18n/admin/languages/create/', {
            'code': 'en-US', 'name': 'Duplicate',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('code', response.data)

    def test_catalog_and_translation_flow(self):
        client = _client(self.admin)
        created = client.post('/api/i18n/admin/keys/create/', {
            'key': '购物车结算提示', 'module': 'mall',
        }, format='json')
        self.assertEqual(created.status_code, 201)
        key_id = created.data['id']

        catalog = client.get('/api/i18n/admin/catalog/', {
            'language': 'en-US', 'search': '购物车结算提示',
        })
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.data['count'], 1)
        self.assertEqual(catalog.data['translated'], 0)

        saved = client.post('/api/i18n/admin/translations/save/', {
            'key_id': key_id, 'language': 'en-US', 'value': 'Checkout hint',
        }, format='json')
        self.assertEqual(saved.status_code, 201)
        self.assertTrue(Translation.objects.filter(
            key_id=key_id, language__code='en-US', value='Checkout hint',
        ).exists())

        catalog = client.get('/api/i18n/admin/catalog/', {
            'language': 'en-US', 'search': '购物车结算提示',
        })
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.data['translated'], 1)
        row = next(item for item in catalog.data['results'] if item['id'] == key_id)
        self.assertEqual(row['translations'], {'en-US': 'Checkout hint'})

    def test_bulk_entries_create_keys(self):
        client = _client(self.admin)
        response = client.post('/api/i18n/admin/translations/bulk/', {
            'language': 'en-US',
            'module': 'mall',
            'entries': {'测试批量词条甲': 'Bulk entry A', '测试批量词条乙': 'Bulk entry B'},
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['saved'], 2)
        self.assertEqual(response.data['created_keys'], 2)
        self.assertEqual(
            Translation.objects.get(key__key='测试批量词条甲', language__code='en-US').value,
            'Bulk entry A',
        )

    def test_long_source_key_allowed(self):
        long_key = '很长的源文案' * 50
        response = _client(self.admin).post('/api/i18n/admin/keys/create/', {
            'key': long_key, 'module': 'common',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(TranslationKey.objects.get(pk=response.data['id']).key), len(long_key))
