from django.db import migrations


class Migration(migrations.Migration):
    """历史迁移：下线未实现的 DIY 页面（已应用，保留以对齐迁移记录）。"""

    dependencies = [
        ('diy', '0001_initial'),
    ]

    operations = [
        migrations.DeleteModel(name='DiyPage'),
    ]
