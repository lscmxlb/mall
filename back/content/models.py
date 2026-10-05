from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils.text import slugify
import uuid

class Category(models.Model):
    """
    分类模型（通用）
    """
    name = models.CharField(max_length=100, verbose_name='分类名称')
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.TextField(blank=True, verbose_name='描述')
    parent = models.ForeignKey(
        'self', 
        null=True, 
        blank=True, 
        on_delete=models.CASCADE,
        verbose_name='父分类'
    )
    
    class Meta:
        app_label = 'content'
        verbose_name = '分类'
        verbose_name_plural = '分类'
        ordering = ['name']
    
    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) or f'cat-{uuid.uuid4().hex[:8]}'
        super().save(*args, **kwargs)

class Tag(models.Model):
    """
    标签模型（通用）
    """
    name = models.CharField(max_length=50, unique=True, verbose_name='标签名称')
    slug = models.SlugField(max_length=50, unique=True, blank=True)
    
    class Meta:
        app_label = 'content'
        verbose_name = '标签'
        verbose_name_plural = '标签'
        ordering = ['name']
    
    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) or f'tag-{uuid.uuid4().hex[:8]}'
        super().save(*args, **kwargs)

class MediaFile(models.Model):
    """
    媒体文件模型（通用)
    """
    FILE_TYPES = [
        ('image', '图片'),
        ('document', '文档'),
        ('video', '视频'),
        ('audio', '音频'),
        ('other', '其他'),
    ]
    
    title = models.CharField(max_length=200, verbose_name='标题')
    file = models.FileField(upload_to='tenants/', blank=True, verbose_name='文件')
    external_url = models.URLField(blank=True, default='', verbose_name='外部存储地址')
    storage_key = models.CharField(max_length=255, blank=True, default='', verbose_name='存储对象键')
    file_type = models.CharField(max_length=20, choices=FILE_TYPES, default='other', verbose_name='文件类型')
    description = models.TextField(blank=True, verbose_name='描述')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='上传者')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        app_label = 'content'
        verbose_name = '媒体文件'
        verbose_name_plural = '媒体文件'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title

    @property
    def storage(self):
        """存储介质：外部对象存储（oss）/ 本地存储（local）。"""
        return 'oss' if self.external_url else 'local'

    @property
    def url(self):
        """对外访问地址：外部存储地址优先，其次本地文件。"""
        if self.external_url:
            return self.external_url
        if self.file:
            try:
                return self.file.url
            except ValueError:
                return ''
        return ''

class ContentBase(models.Model):
    """
    内容基础模型（抽象基类）
    """
    title = models.CharField(max_length=200, verbose_name='标题')
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    summary = models.TextField(blank=True, verbose_name='摘要')
    content = models.TextField(verbose_name='内容')
    status = models.CharField(
        max_length=20,
        choices=[
            ('draft', '草稿'),
            ('published', '已发布'),
            ('archived', '已归档'),
        ],
        default='draft',
        verbose_name='状态'
    )
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='发布时间')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='%(class)s_created', verbose_name='创建者')
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='%(class)s_updated', verbose_name='更新者')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        app_label = 'content'
        abstract = True
    
    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or f'item-{uuid.uuid4().hex[:10]}'
            slug, suffix = base, 2
            while type(self).objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{suffix}'
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)

class ContentRelation(models.Model):
    """
    内容关联模型（用于多对多关系）
    """
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    
    related_content_type = models.ForeignKey(
        ContentType, 
        on_delete=models.CASCADE, 
        related_name='related_to'
    )
    related_object_id = models.PositiveIntegerField()
    related_content_object = GenericForeignKey('related_content_type', 'related_object_id')
    
    relation_type = models.CharField(max_length=50, verbose_name='关联类型')
    
    class Meta:
        app_label = 'content'
        verbose_name = '内容关联'
        verbose_name_plural = '内容关联'