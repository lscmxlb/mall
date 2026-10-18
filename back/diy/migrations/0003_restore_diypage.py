from django.db import migrations, models


class Migration(migrations.Migration):
    """重建 DIY 页面模型，新增发布快照 published_components。"""

    dependencies = [
        ('diy', '0002_delete_diypage'),
    ]

    operations = [
        migrations.CreateModel(
            name='DiyPage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, verbose_name='页面名称')),
                ('page_code', models.CharField(max_length=50, unique=True, verbose_name='页面标识')),
                ('page_type', models.CharField(
                    choices=[('home', '首页'), ('activity', '活动页'), ('custom', '自定义页')],
                    default='custom', max_length=20, verbose_name='页面类型',
                )),
                ('components', models.JSONField(
                    blank=True, default=list, help_text='编辑中的区块 JSON 配置', verbose_name='组件配置',
                )),
                ('published_components', models.JSONField(
                    blank=True, default=list, help_text='发布时快照，H5 渲染以此为准', verbose_name='已发布组件配置',
                )),
                ('status', models.CharField(
                    choices=[('draft', '草稿'), ('published', '已发布'), ('offline', '已下线')],
                    default='draft', max_length=20, verbose_name='状态',
                )),
                ('preview_image', models.CharField(blank=True, default='', max_length=500, verbose_name='封面图')),
                ('publish_at', models.DateTimeField(blank=True, null=True, verbose_name='发布时间')),
                ('sort_order', models.IntegerField(default=0, verbose_name='排序')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
            ],
            options={
                'verbose_name': 'DIY页面',
                'verbose_name_plural': 'DIY页面',
                'ordering': ['sort_order', '-created_at'],
            },
        ),
    ]
