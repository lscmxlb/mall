"""M4-10 知识库：分类/条目/索引检索/同义词/评论/API。"""
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import search, services
from .models import (
    KnowledgeCategory,
    KnowledgeComment,
    KnowledgeEntry,
    KnowledgeIndex,
    KnowledgePosting,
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


class FullTextSearchTests(KnowledgeBase):
    """倒排索引 + BM25 全文检索。"""

    def make(self, title, content='', tags='', publish=True):
        entry = services.create_entry(title=title, content=content, tags=tags)
        if publish:
            services.publish_entry(entry)
        return entry

    def test_tokenize_cjk_bigram_and_alnum(self):
        tokens = search.tokenize('新品发布 A1')
        self.assertIn('新品', tokens)
        self.assertIn('发布', tokens)
        self.assertIn('a1', tokens)

    def test_index_builds_postings_and_length(self):
        entry = services.create_entry(title='退款流程', content='订单页申请退款', tags='退款')
        posting = KnowledgePosting.objects.get(entry=entry, term='退款')
        self.assertGreater(posting.tf, 0)
        self.assertEqual(posting.title_tf, 1)
        self.assertGreaterEqual(posting.tag_tf, 1)
        index = KnowledgeIndex.objects.get(entry=entry)
        expected = sum(len(search.tokenize(part)) for part in (
            '退款流程', '订单页申请退款', '退款', '文章'))
        self.assertEqual(index.token_count, expected)
        self.assertEqual(index.title_token_count, len(search.tokenize('退款流程')))

    def test_title_match_ranks_above_body(self):
        body_hit = self.make('开票说明', content='登录后台即可发票开具')
        title_hit = self.make('发票开具', content='登录后台操作')
        rows = services.search_ranked('发票')
        self.assertEqual([row['entry'].pk for row in rows],
                         [title_hit.pk, body_hit.pk])
        self.assertGreater(rows[0]['score'], rows[1]['score'])

    def test_snippet_marks_hit(self):
        entry = self.make('退款说明', content='在订单页面提交退款申请，审核通过后退回原路')
        rows = services.search_ranked('退款')
        self.assertEqual(rows[0]['entry'].pk, entry.pk)
        self.assertIn('【退款】', rows[0]['entry'].search_snippet)
        self.assertIn('退款', rows[0]['entry'].search_matched)

    def test_synonym_and_stopword_apply_to_search(self):
        services.save_synonym(term='退货', synonyms='退款')
        services.save_stopword('的')
        entry = self.make('退款处理', content='审核通过后到账')
        self.assertEqual(
            [row['entry'].pk for row in services.search_ranked('退货')], [entry.pk])
        self.assertEqual(
            [row['entry'].pk for row in services.search_ranked('的 退款')], [entry.pk])

    def test_draft_and_archived_hidden(self):
        draft = services.create_entry(title='内测流程')
        self.assertEqual(services.search_ranked('内测'), [])
        published = self.make('旧流程')
        services.archive_entry(published)
        self.assertEqual(services.search_ranked('旧流程'), [])
        archived_rows = services.search_ranked('旧流程', include_archived=True)
        self.assertEqual(archived_rows[0]['entry'].pk, published.pk)
        self.assertIn(draft.pk, [row['entry'].pk for row in archived_rows])

    def test_search_entries_keeps_bm25_order(self):
        first = self.make('退款指南')
        second = self.make('订单说明', content='这里提到退款一次')
        pks = list(services.search_entries('退款').values_list('pk', flat=True))
        self.assertEqual(pks, [first.pk, second.pk])

    def test_rebuild_command(self):
        entry = self.make('索引重建')
        KnowledgePosting.objects.filter(entry=entry).delete()
        call_command('rebuild_knowledge_index', verbosity=0)
        self.assertTrue(KnowledgePosting.objects.filter(entry=entry).exists())
        self.assertEqual(
            [row['entry'].pk for row in services.search_ranked('索引重建')], [entry.pk])

    def test_api_search_returns_score_and_snippet(self):
        entry = self.make('如何开票', content='登录后台开具发票')
        client = self.api()
        resp = client.get('/api/knowledge/entries/search/?q=开票')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['count'], 1)
        row = resp.data['results'][0]
        self.assertEqual(row['id'], entry.pk)
        self.assertIsNotNone(row['score'])
        self.assertIn('【开票】', row['snippet'])

        listed = client.get('/api/knowledge/entries/?q=开票')
        self.assertEqual(listed.data['count'], 1)
        self.assertIn('【开票】', listed.data['results'][0]['snippet'])

    def test_api_reindex_permission(self):
        entry = self.make('索引管理')
        KnowledgePosting.objects.filter(entry=entry).delete()
        denied = self.api(self.plain_token).post('/api/knowledge/entries/reindex/')
        self.assertEqual(denied.status_code, 403)
        ok = self.api().post('/api/knowledge/entries/reindex/')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertGreaterEqual(ok.data['entries'], 1)
        self.assertTrue(KnowledgePosting.objects.filter(entry=entry).exists())
