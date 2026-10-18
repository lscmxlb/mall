"""P3 i18n models - Language & Translation"""
from django.db import models

__all__ = ['Language', 'TranslationKey', 'Translation']


class Language(models.Model):
    """多语言配置"""
    code = models.CharField('语言代码', max_length=10, unique=True, help_text='如: zh-CN, en-US')
    name = models.CharField('语言名称', max_length=50)
    is_default = models.BooleanField('是否默认语言', default=False)
    is_active = models.BooleanField('是否启用', default=True)
    sort_order = models.IntegerField('排序', default=0)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = '语言'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.code})'


class TranslationKey(models.Model):
    """翻译键（以源文案为键）"""
    key = models.CharField('翻译键', max_length=500, unique=True)
    module = models.CharField('所属模块', max_length=50, blank=True, default='common')
    description = models.CharField('描述', max_length=200, blank=True, default='')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '翻译键'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.key


class Translation(models.Model):
    """翻译值"""
    key = models.ForeignKey(TranslationKey, on_delete=models.CASCADE, related_name='translations', verbose_name='翻译键')
    language = models.ForeignKey(Language, on_delete=models.CASCADE, related_name='translations', verbose_name='语言')
    value = models.TextField('翻译内容')
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        unique_together = ['key', 'language']
        verbose_name = '翻译'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.key.key} [{self.language.code}]'
