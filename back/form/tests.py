from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import FormInput
from .schema import normalize_fields, validate_submission
from .serializers import FormInputSerializer

User = get_user_model()


def _client(user=None):
    client = APIClient()
    if user is not None:
        client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=user).key}')
    return client


FIELD_SCHEMA = [
    {'name': 'nickname', 'label': '昵称', 'type': 'text', 'required': True, 'max_length': 20},
    {'name': 'email', 'label': '邮箱', 'type': 'email', 'required': True},
    {'name': 'score', 'label': '评分', 'type': 'rating', 'required': True},
    {'name': 'tags', 'label': '兴趣', 'type': 'checkbox', 'options': ['购物', '资讯']},
]


class FormSchemaTests(TestCase):
    def test_normalize_fields_defaults(self):
        fields = normalize_fields([{'name': 'title', 'label': '标题', 'type': 'text'}])
        self.assertEqual(fields[0]['type'], 'text')
        self.assertFalse(fields[0]['required'])
        self.assertEqual(fields[0]['placeholder'], '')

    def test_normalize_rejects_unknown_type_and_duplicate_name(self):
        with self.assertRaises(Exception):
            normalize_fields([{'name': 'a', 'label': 'A', 'type': 'unknown'}])
        with self.assertRaises(Exception):
            normalize_fields([
                {'name': 'a', 'label': 'A', 'type': 'text'},
                {'name': 'a', 'label': 'B', 'type': 'text'},
            ])

    def test_option_field_requires_options(self):
        with self.assertRaises(Exception):
            normalize_fields([{'name': 'choice', 'label': '选择', 'type': 'select'}])

    def test_validate_submission_cleans_and_reports_errors(self):
        cleaned = validate_submission(FIELD_SCHEMA, {
            'nickname': ' 小明 ',
            'email': 'a@b.com',
            'score': 4,
            'tags': ['购物'],
            'unknown': 'ignored',
        })
        self.assertEqual(cleaned['nickname'], '小明')
        self.assertNotIn('unknown', cleaned)

        with self.assertRaises(Exception) as ctx:
            validate_submission(FIELD_SCHEMA, {'nickname': '', 'email': 'bad-email', 'score': 9, 'tags': ['其他']})
        errors = ctx.exception.detail['data']
        self.assertIn('nickname', errors)
        self.assertIn('email', errors)
        self.assertIn('score', errors)
        self.assertIn('tags', errors)

    def test_serializer_rejects_bad_form_code(self):
        serializer = FormInputSerializer(data={
            'name': '测试', 'form_code': '中文标识', 'form_type': 'custom', 'fields': [],
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('form_code', serializer.errors)


class FormApiTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('form_admin', 'form@example.com', 'pass12345')
        self.client = _client(self.admin)

    def _create(self, **overrides):
        payload = {
            'name': '用户满意度调查',
            'form_code': 'satisfaction',
            'form_type': 'survey',
            'description': '欢迎填写',
            'fields': FIELD_SCHEMA,
        }
        payload.update(overrides)
        return self.client.post('/api/form/admin/create/', payload, format='json')

    def test_draft_is_hidden_from_public(self):
        response = self._create()
        self.assertEqual(response.status_code, 201, response.data)
        public = _client().get('/api/forms/satisfaction/')
        self.assertEqual(public.status_code, 404)

    def test_publish_requires_fields_then_exposes_public(self):
        empty = self._create(fields=[])
        self.assertEqual(empty.status_code, 201, empty.data)
        form = FormInput.objects.get(form_code='satisfaction')
        publish = self.client.post(f'/api/form/admin/{form.id}/status/', {'status': 'active'}, format='json')
        self.assertEqual(publish.status_code, 400)

        update = self.client.put(f'/api/form/admin/{form.id}/', {
            'name': form.name, 'form_code': form.form_code, 'form_type': form.form_type,
            'description': '', 'fields': FIELD_SCHEMA,
        }, format='json')
        self.assertEqual(update.status_code, 200, update.data)
        publish = self.client.post(f'/api/form/admin/{form.id}/status/', {'status': 'active'}, format='json')
        self.assertEqual(publish.status_code, 200, publish.data)

        public = _client().get('/api/forms/satisfaction/')
        self.assertEqual(public.status_code, 200)
        self.assertEqual(len(public.data['fields']), 4)
        self.assertEqual(public.data['fields'][2]['max'], 5)

    def test_submit_validates_and_increments_count(self):
        self._create()
        form = FormInput.objects.get(form_code='satisfaction')
        form.status = 'active'
        form.save(update_fields=['status'])

        invalid = _client().post('/api/forms/satisfaction/submit/', {
            'data': {'nickname': '', 'email': 'bad', 'score': 4},
        }, format='json')
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(FormInput.objects.get(pk=form.pk).submit_count, 0)

        response = _client().post('/api/forms/satisfaction/submit/', {
            'data': {'nickname': '小红', 'email': 'red@example.com', 'score': 5, 'tags': ['资讯']},
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        form.refresh_from_db()
        self.assertEqual(form.submit_count, 1)
        self.assertEqual(form.submissions.count(), 1)
        self.assertEqual(form.submissions.first().data['nickname'], '小红')

    def test_submissions_pagination_and_delete(self):
        self._create()
        form = FormInput.objects.get(form_code='satisfaction')
        form.status = 'active'
        form.save(update_fields=['status'])
        for index in range(3):
            _client().post('/api/forms/satisfaction/submit/', {
                'data': {'nickname': f'用户{index}', 'email': f'u{index}@example.com', 'score': 3},
            }, format='json')

        listing = self.client.get(f'/api/form/admin/{form.id}/submissions/?page=1&page_size=2')
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data['count'], 3)
        self.assertEqual(len(listing.data['results']), 2)
        self.assertEqual(listing.data['form']['form_code'], 'satisfaction')

        submission_id = listing.data['results'][0]['id']
        deleted = self.client.delete(f'/api/form/admin/submissions/{submission_id}/delete/')
        self.assertEqual(deleted.status_code, 200)
        form.refresh_from_db()
        self.assertEqual(form.submit_count, 2)

    def test_admin_permissions(self):
        anonymous = _client().get('/api/form/admin/list/')
        self.assertEqual(anonymous.status_code, 401)

        staff = User.objects.create_user('plain_user', password='pass12345')
        forbidden = _client(staff).get('/api/form/admin/list/')
        self.assertEqual(forbidden.status_code, 403)

    def test_list_search_and_status_filter(self):
        self._create()
        self._create(name='反馈表', form_code='feedback_form', form_type='feedback')
        response = self.client.get('/api/form/admin/list/?search=反馈')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['form_code'], 'feedback_form')

        filtered = self.client.get('/api/form/admin/list/?status=draft')
        self.assertEqual(filtered.data['count'], 2)
