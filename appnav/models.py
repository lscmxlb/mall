from django.db import models


class AppTabbar(models.Model):
    """APP底部导航栏"""
    TARGET_TYPE_CHOICES = [
        ('page', '页面'),
        ('url', '外部链接'),
        ('miniapp', '小程序'),
    ]

    name = models.CharField('导航名称', max_length=50)
    icon = models.CharField('默认图标', max_length=100, help_text='图标类名或路径')
    active_icon = models.CharField('选中图标', max_length=100, blank=True, default='')
    target_type = models.CharField('目标类型', max_length=20, choices=TARGET_TYPE_CHOICES, default='page')
    target_path = models.CharField('目标路径', max_length=255)
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = 'APP底部导航'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class AppHomeNav(models.Model):
    """APP首页导航"""
    nav_name = models.CharField('导航名称', max_length=50)
    icon = models.CharField('图标', max_length=100)
    target_type = models.CharField('目标类型', max_length=20, choices=AppTabbar.TARGET_TYPE_CHOICES, default='page')
    target_path = models.CharField('目标路径', max_length=255)
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = 'APP首页导航'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.nav_name


class AppCenterNav(models.Model):
    """APP个人中心导航"""
    nav_name = models.CharField('导航名称', max_length=50)
    icon = models.CharField('图标', max_length=100)
    target_type = models.CharField('目标类型', max_length=20, choices=AppTabbar.TARGET_TYPE_CHOICES, default='page')
    target_path = models.CharField('目标路径', max_length=255)
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    need_login = models.BooleanField('需要登录', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = 'APP个人中心导航'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.nav_name
