"""M4-10 知识库：分类/条目/索引检索/同义词/评论/API。"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import services
from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    KnowledgeIndex,
    StopWord,
    Synonym,
)

User = get_user_model()


class KnowledgeBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('kb_admin', 'kb@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('kb_user', 'kb2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.category = services.create_category(code='FAQ', name='常见问题')

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class CategoryTests(KnowledgeBase):
    def test_two_level_limit_and_guards(self):
        child = services.create_category(code='FAQ-REFUND', name='退款', parent=self.category)
        self.assertEqual(child.parent, self.category)
        with self.assertRaises(ValueError):
            services.create_category(code='FAQ-X', name='三级', parent=child)
        with self.assertRaises(ValueError):
            services.delete_category(self.category)
        entry = services.create_entry(title='退款流程', category=child)
        with self.assertRaises(ValueError):
            services.delete_category(child)
        entry.delete()
        services.delete_category(child)


class EntrySearchTests(KnowledgeBase):
    def test_publish_and_index(self):
        entry = services.create_entry(title='如何申请退款', content='在订单页点击退款')
        self.assertEqual(
            KnowledgeIndex.objects.get(entry=entry).search_text,
            '如何申请退款 在订单页点击退款 文章',
        )
        self.assertFalse(services.search_entries('退款').exists())
        services.publish_entry(entry)
        self.assertTrue(services.search_entries('退款').exists())
        services.record_view(entry)
        entry.refresh_from_db()
        self.assertEqual(entry.view_count, 1)

    def test_synonym_expansion(self):
        services.save_synonym(term='退货', synonyms='退款,退钱')
        entry = services.create_entry(title='售后退款说明')
        services.publish_entry(entry)
        self.assertEqual(
            list(services.search_entries('退货').values_list('pk', flat=True)),
            [entry.pk])
        self.assertIn('退款', services.expand_terms('退货'))

    def test_stopword(self):
        services.save_stopword('的')
        entry = services.create_entry(title='发票开具')
        services.publish_entry(entry)
        self.assertTrue(services.search_entries('的 发票').exists())
        self.assertEqual(services.expand_terms('的 发票'), ['发票'])

    def test_archive_hides(self):
        entry = services.create_entry(title='旧流程')
        services.publish_entry(entry)
        services.archive_entry(entry)
        self.assertFalse(services.search_entries('旧流程').exists())
        self.assertTrue(services.search_entries('旧流程', include_archived=True).exists())


class CommentTests(KnowledgeBase):
    def test_comments(self):
        entry = services.create_entry(title='FAQ')
        services.add_comment(entry, '有帮助')
        services.add_comment(entry, '内部备注', is_internal=True)
        self.assertEqual(KnowledgeComment.objects.filter(entry=entry).count(), 2)

    def test_stats(self):
        entry = services.create_entry(title='A')
        services.publish_entry(entry)
        stats = services.knowledge_stats()
        self.assertEqual(stats['entries'], 1)
        self.assertEqual(stats['published'], 1)


class KnowledgeApiTests(KnowledgeBase):
    def test_permissions_and_flow(self):
        denied = self.api(self.plain_token).post(
            '/api/knowledge/entries/create/', {'title': 'X'}, format='json')
        self.assertEqual(denied.status_code, 403)

        client = self.api()
        created = client.post(
            '/api/knowledge/categories/create/',
            {'code': 'HOWTO', 'name': '操作指引'}, format='json')
        self.assertEqual(created.status_code, 201, created.data)

        entry = client.post(
            '/api/knowledge/entries/create/',
            {'title': '如何开票', 'category_id': created.data['id'],
             'content': '登录后台开具发票', 'tags': '发票,开票'},
            format='json')
        self.assertEqual(entry.status_code, 201, entry.data)

        not_found = client.get('/api/knowledge/entries/search/?q=开票')
        self.assertEqual(not_found.data['count'], 0)

        published = client.post(
            f"/api/knowledge/entries/{entry.data['id']}/publish/")
        self.assertEqual(published.status_code, 200, published.data)

        found = client.get('/api/knowledge/entries/search/?q=开票')
        self.assertEqual(found.data['count'], 1)

        comment = client.post(
            f"/api/knowledge/entries/{entry.data['id']}/comments/",
            {'body': '很好用', 'is_internal': True}, format='json')
        self.assertEqual(comment.status_code, 201, comment.data)

        plain_comments = self.api(self.plain_token).get(
            f"/api/knowledge/entries/{entry.data['id']}/comments/")
        self.assertEqual(plain_comments.status_code, 403)

        admin_comments = client.get(
            f"/api/knowledge/entries/{entry.data['id']}/comments/")
        self.assertEqual(admin_comments.status_code, 200)
        self.assertEqual(len(admin_comments.data), 1)

        stats = client.get('/api/knowledge/stats/')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data['entries'], 1)
