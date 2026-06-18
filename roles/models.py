from django.db import models
from django.contrib.auth.models import Group, Permission

class Role(models.Model):
    """
    自定义角色模型
    """
    name = models.CharField(max_length=100, unique=True, verbose_name='角色名称')
    description = models.TextField(blank=True, verbose_name='描述')
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        verbose_name='权限'
    )
    
    class Meta:
        verbose_name = '角色'
        verbose_name_plural = '角色'
        ordering = ['name']
    
    def __str__(self):
        return self.name