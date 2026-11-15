"""M0 数据权限接线：生产单存量回填组织（默认）与部门（取自创建人档案）。"""
from django.db import migrations


def backfill(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    AdminProfile = apps.get_model('users', 'AdminProfile')
    ProductionOrder = apps.get_model('production', 'ProductionOrder')

    org = Org.objects.filter(is_default=True).first() or Org.objects.order_by('sort_order', 'id').first()
    if org is not None:
        ProductionOrder.objects.filter(org__isnull=True).update(org=org)

    for user_id, dept_id in AdminProfile.objects.exclude(department__isnull=True).values_list('user_id', 'department_id'):
        ProductionOrder.objects.filter(created_by_id=user_id, department__isnull=True).update(department_id=dept_id)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('production', '0006_productionorder_department_productionorder_org'),
        ('roles', '0017_seed_default_org'),
        ('users', '0009_adminprofile_fix'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
