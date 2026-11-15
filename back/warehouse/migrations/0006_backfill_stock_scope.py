"""M0 数据权限接线：仓库与库存流水存量回填组织/部门（组织取仓库或默认，部门取自操作人档案）。"""
from django.db import migrations


def backfill(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    AdminProfile = apps.get_model('users', 'AdminProfile')
    Warehouse = apps.get_model('warehouse', 'Warehouse')
    StockMovement = apps.get_model('warehouse', 'StockMovement')

    org = Org.objects.filter(is_default=True).first() or Org.objects.order_by('sort_order', 'id').first()
    if org is None:
        return
    Warehouse.objects.filter(org__isnull=True).update(org=org)
    StockMovement.objects.filter(org__isnull=True).update(org=org)

    for user_id, dept_id in AdminProfile.objects.exclude(department__isnull=True).values_list('user_id', 'department_id'):
        StockMovement.objects.filter(operator_id=user_id, department__isnull=True).update(department_id=dept_id)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0005_stockmovement_department_stockmovement_org_and_more'),
        ('roles', '0017_seed_default_org'),
        ('users', '0009_adminprofile_fix'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
