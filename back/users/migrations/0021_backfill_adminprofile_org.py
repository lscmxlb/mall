"""M0 数据权限接线：管理员档案补所属组织（默认组织），部门维度维持现状。"""
from django.db import migrations


def backfill_org(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    AdminProfile = apps.get_model('users', 'AdminProfile')
    org = Org.objects.filter(is_default=True).first() or Org.objects.order_by('sort_order', 'id').first()
    if org is None:
        return
    AdminProfile.objects.filter(org__isnull=True).update(org=org)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0020_adminprofile_org'),
        ('roles', '0017_seed_default_org'),
    ]

    operations = [
        migrations.RunPython(backfill_org, noop),
    ]
