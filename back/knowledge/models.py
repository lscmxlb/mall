"""知识库模型（M4-10，对标 Compiere K_Entry/K_Category/K_Index/K_Synonym）。"""
from django.conf import settings
from django.db import models


class KnowledgeCategory(models.Model):
    """知识分类（对标 K_Category），支持两级树。"""

    code = models.CharField(max_length=50, unique=True, verbose_name='分类编码')
    name = models.CharField(max_length=100, verbose_name='分类名称')
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT,
        related_name='children', verbose_name='上级分类',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '知识分类'
        verbose_name_plural = '知识分类'
        ordering = ['sort_order', 'code']

    def __str__(self):
        return f'{self.code} {self.name}'


class KnowledgeEntry(models.Model):
    """知识条目（对标 K_Entry）：文章/FAQ/操作指引。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        PUBLISHED = 'published', '已发布'
        ARCHIVED = 'archived', '已归档'

    class EntryType(models.TextChoices):
        ARTICLE = 'article', '文章'
        FAQ = 'faq', '常见问题'
        HOWTO = 'howto', '操作指引'

    code = models.CharField(max_length=50, unique=True, verbose_name='条目编号')
    title = models.CharField(max_length=200, verbose_name='标题')
    category = models.ForeignKey(
        KnowledgeCategory, null=True, blank=True, on_delete=models.PROTECT,
        related_name='entries', verbose_name='分类',
    )
    entry_type = models.CharField(
        max_length=20, choices=EntryType.choices, default=EntryType.ARTICLE,
        verbose_name='条目类型',
    )
    content = models.TextField(blank=True, default='', verbose_name='正文')
    tags = models.CharField(max_length=300, blank=True, default='', verbose_name='标签(逗号分隔)')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    source_url = models.CharField(max_length=500, blank=True, default='', verbose_name='来源链接')
    view_count = models.PositiveIntegerField(default=0, verbose_name='阅读数')
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='发布时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='knowledge_entries_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '知识条目'
        verbose_name_plural = '知识条目'
        ordering = ['-updated_at', '-id']
        indexes = [
            models.Index(fields=['status', 'category'], name='idx_knowledge_status_cat'),
        ]

    def __str__(self):
        return f'{self.code} {self.title}'


class KnowledgeIndex(models.Model):
    """全文索引（对标 K_Index）：每条目一行，保存归一化检索文本与文档长度。"""

    entry = models.OneToOneField(
        KnowledgeEntry, on_delete=models.CASCADE, related_name='index', verbose_name='条目',
    )
    search_text = models.TextField(blank=True, default='', verbose_name='检索文本')
    keywords = models.CharField(max_length=500, blank=True, default='', verbose_name='关键词')
    token_count = models.PositiveIntegerField(default=0, verbose_name='文档词数')
    title_token_count = models.PositiveIntegerField(default=0, verbose_name='标题词数')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '知识索引'
        verbose_name_plural = '知识索引'

    def __str__(self):
        return f'index:{self.entry_id}'


class KnowledgePosting(models.Model):
    """倒排索引项：某个词在条目中的词频（正文/标题/标签分列，用于 BM25 加权）。"""

    entry = models.ForeignKey(
        KnowledgeEntry, on_delete=models.CASCADE,
        related_name='postings', verbose_name='条目',
    )
    term = models.CharField(max_length=64, verbose_name='词项')
    tf = models.PositiveIntegerField(default=0, verbose_name='正文词频')
    title_tf = models.PositiveIntegerField(default=0, verbose_name='标题词频')
    tag_tf = models.PositiveIntegerField(default=0, verbose_name='标签词频')

    class Meta:
        verbose_name = '知识倒排项'
        verbose_name_plural = '知识倒排项'
        constraints = [
            models.UniqueConstraint(fields=['entry', 'term'], name='uniq_knowledge_entry_term'),
        ]
        indexes = [
            models.Index(fields=['term'], name='idx_knowledge_post_term'),
            models.Index(fields=['term', 'entry'], name='idx_knowledge_post_term_entry'),
        ]

    def __str__(self):
        return f'{self.term}:{self.entry_id}'


class KnowledgeComment(models.Model):
    """条目评论（对标 K_Comment）。"""

    entry = models.ForeignKey(
        KnowledgeEntry, on_delete=models.CASCADE, related_name='comments', verbose_name='条目',
    )
    body = models.TextField(verbose_name='内容')
    is_internal = models.BooleanField(default=False, verbose_name='仅内部可见')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='knowledge_comments', verbose_name='评论人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '知识评论'
        verbose_name_plural = '知识评论'
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'comment:{self.entry_id}'


class Synonym(models.Model):
    """同义词组（对标 K_Synonym）：支持检索扩展。"""

    term = models.CharField(max_length=100, unique=True, verbose_name='词')
    synonyms = models.CharField(max_length=500, verbose_name='同义词(逗号分隔)')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '同义词'
        verbose_name_plural = '同义词'
        ordering = ['term']

    def __str__(self):
        return self.term

    def alternatives(self):
        return [w.strip().lower() for w in (self.synonyms or '').split(',') if w.strip()]


class StopWord(models.Model):
    """停用词（对标 K_Index stop words）。"""

    word = models.CharField(max_length=50, unique=True, verbose_name='停用词')
    is_active = models.BooleanField(default=True, verbose_name='启用')

    class Meta:
        verbose_name = '停用词'
        verbose_name_plural = '停用词'
        ordering = ['word']

    def __str__(self):
        return self.word
