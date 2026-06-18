from django.db import models


class File(models.Model):
    """文件管理 - 存储驱动"""
    STORAGE_CHOICES = [
        ('local', '本地存储'),
        ('oss', '阿里云OSS'),
        ('cos', '腾讯云COS'),
        ('qiniu', '七牛云'),
    ]

    name = models.CharField('文件名', max_length=255)
    original_name = models.CharField('原始文件名', max_length=255, blank=True, default='')
    storage_type = models.CharField('存储类型', max_length=20, choices=STORAGE_CHOICES, default='local')
    file_path = models.CharField('文件路径', max_length=500)
    file_size = models.IntegerField('文件大小(字节)', default=0)
    mime_type = models.CharField('MIME类型', max_length=100, blank=True, default='')
    url = models.CharField('访问URL', max_length=500, blank=True, default='')
    uploaded_by = models.CharField('上传用户', max_length=100, blank=True, default='')
    created_at = models.DateTimeField('上传时间', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '文件'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name
