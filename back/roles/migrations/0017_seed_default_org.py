"""M0 数据权限接线：建默认组织「总部」并把存量部门挂到该组织下。

组织维度参与过滤后，存量账号/单据必须都有归属；默认组织为单组织部署的兜底。
不做角色组织授权——未配置授权时组织维度自动跳过（见 roles.services.user_org_ids）。
"""
from django.db import migrations

DEFAULT_ORG_CODE = 'HQ'
DEFAULT_ORG_NAME = '总部'


def seed_default_org(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    Department = apps.get_model('roles', 'Department')

    org, _ = Org.objects.get_or_create(
        code=DEFAULT_ORG_CODE,
        defaults={'name': DEFAULT_ORG_NAME, 'is_default': True, 'status': True, 'sort_order': 0},
    )
    if not org.is_default:
        Org.objects.exclude(pk=org.pk).update(is_default=False)
        org.is_default = True
        org.save(update_fields=['is_default'])
    Department.objects.filter(org__isnull=True).update(org=org)


def unseed_default_org(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    Department = apps.get_model('roles', 'Department')
    org = Org.objects.filter(code=DEFAULT_ORG_CODE).first()
    if org is None:
        return
    Department.objects.filter(org=org).update(org=None)
    org.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0016_org_department_org_roleorg'),
    ]

    operations = [
        migrations.RunPython(seed_default_org, unseed_default_org),
    ]
