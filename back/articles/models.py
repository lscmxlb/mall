from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from content.models import ContentBase, Category, Tag, MediaFile

User = get_user_model()

class Article(ContentBase):
    """
    文章模型
    """
    categories = models.ManyToManyField(Category, blank=True, verbose_name='分类')
    tags = models.ManyToManyField(Tag, blank=True, verbose_name='标签')
    featured_image = models.ForeignKey(
        MediaFile, 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL,
        verbose_name='特色图片'
    )
    read_time = models.PositiveIntegerField(default=0, verbose_name='阅读时间（分钟）')
    views = models.PositiveIntegerField(default=0, verbose_name='浏览量')
    
    class Meta:
        app_label = 'articles'
        verbose_name = '文章'
        verbose_name_plural = '文章'
        ordering = ['-published_at', '-created_at']
    
    def __str__(self):
        return self.title

class ArticleComment(models.Model):
    """
    文章评论模型
    """
    article = models.ForeignKey(Article, on_delete=models.CASCADE, verbose_name='文章')
    author = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='作者')
    content = models.TextField(verbose_name='评论内容')
    parent = models.ForeignKey(
        'self', 
        null=True, 
        blank=True, 
        on_delete=models.CASCADE,
        verbose_name='父评论'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '待审核'),
            ('approved', '已批准'),
            ('rejected', '已拒绝'),
        ],
        default='pending',
        verbose_name='状态'
    )
    
    class Meta:
        verbose_name = '文章评论'
        verbose_name_plural = '文章评论'
        ordering = ['-created_at']
    
    def __str__(self):
        return f'评论 by {self.author.username} on {self.article.title}'