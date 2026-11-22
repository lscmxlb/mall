from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Article, ArticleComment


class ArticleCommentAdminApiTests(TestCase):
    """文章评论管理接口：列表筛选、审核状态、删除。"""

    def setUp(self):
        user_model = get_user_model()
        self.author = user_model.objects.create_user(
            username='comment-author', email='author@example.com', password='test-pass-123'
        )
        self.article = Article.objects.create(
            title='评论接口测试文章', content='正文', created_by=self.author
        )
        self.comment = ArticleComment.objects.create(
            article=self.article, author=self.author, content='待审核评论', status='pending'
        )
        self.client = APIClient()
        self.client.force_login(self.author)

    def test_list_returns_author_display_fields_and_filters_status(self):
        url = reverse('article_comments', args=[self.article.id])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['author_name'], 'comment-author')
        self.assertEqual(response.data[0]['author_email'], 'author@example.com')

        approved = self.client.get(url, {'status': 'approved'})
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data, [])

    def test_update_comment_status(self):
        url = reverse('article_comment_status', args=[self.comment.id])

        response = self.client.patch(url, {'status': 'approved'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'approved')
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.status, 'approved')

        invalid = self.client.patch(url, {'status': 'unknown'}, format='json')
        self.assertEqual(invalid.status_code, 400)

    def test_delete_comment(self):
        url = reverse('article_comment_delete', args=[self.comment.id])

        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ArticleComment.objects.filter(pk=self.comment.pk).exists())

        missing = self.client.delete(url)
        self.assertEqual(missing.status_code, 404)
