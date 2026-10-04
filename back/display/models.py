from django.db import models


class Slide(models.Model):
    """轮播图（首页广告/促销）"""
    POSITION_CHOICES = [
        ('home', '首页'),
        ('category', '分类页'),
        ('product', '商品详情页'),
    ]
    TARGET_TYPE_CHOICES = [
        ('product', '商品'),
        ('category', '分类'),
        ('article', '文章'),
        ('url', '外部链接'),
    ]

    title = models.CharField(max_length=100, verbose_name='标题')
    image_url = models.CharField(max_length=500, verbose_name='图片URL')
    position = models.CharField(max_length=20, choices=POSITION_CHOICES, default='home', verbose_name='展示位置')
    target_type = models.CharField(max_length=20, choices=TARGET_TYPE_CHOICES, blank=True, verbose_name='跳转类型')
    target_id = models.PositiveIntegerField(null=True, blank=True, verbose_name='跳转目标ID')
    target_url = models.CharField(max_length=500, blank=True, verbose_name='跳转URL')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    start_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    end_at = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')
    click_count = models.PositiveIntegerField(default=0, verbose_name='点击次数')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '轮播图'
        verbose_name_plural = '轮播图'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.title


class Navigation(models.Model):
    """导航菜单"""
    POSITION_CHOICES = [
        ('header', '顶部导航'),
        ('footer', '底部导航'),
        ('sidebar', '侧边导航'),
        ('mobile', '移动端导航'),
    ]
    TARGET_TYPE_CHOICES = [
        ('page', '内部页面'),
        ('product', '商品'),
        ('category', '分类'),
        ('url', '外部链接'),
    ]

    name = models.CharField(max_length=100, verbose_name='名称')
    position = models.CharField(max_length=20, choices=POSITION_CHOICES, default='header', verbose_name='位置')
    icon = models.CharField(max_length=100, blank=True, verbose_name='图标类名')
    target_type = models.CharField(max_length=20, choices=TARGET_TYPE_CHOICES, default='page', verbose_name='跳转类型')
    target_path = models.CharField(max_length=200, blank=True, verbose_name='内部路径')
    target_url = models.CharField(max_length=500, blank=True, verbose_name='外部链接')
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='children', verbose_name='父级菜单'
    )
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '导航菜单'
        verbose_name_plural = '导航菜单'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name


class QuickNav(models.Model):
    """快捷菜单（悬浮按钮/快捷入口）"""
    TARGET_TYPE_CHOICES = [
        ('page', '内部页面'),
        ('product', '商品'),
        ('activity', '活动页'),
        ('url', '外部链接'),
    ]

    name = models.CharField(max_length=100, verbose_name='名称')
    icon = models.CharField(max_length=100, verbose_name='图标类名')
    bg_color = models.CharField(max_length=20, blank=True, verbose_name='背景色')
    target_type = models.CharField(max_length=20, choices=TARGET_TYPE_CHOICES, default='page', verbose_name='跳转类型')
    target_path = models.CharField(max_length=200, blank=True, verbose_name='内部路径')
    target_url = models.CharField(max_length=500, blank=True, verbose_name='外部链接')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    start_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    end_at = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '快捷菜单'
        verbose_name_plural = '快捷菜单'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name
