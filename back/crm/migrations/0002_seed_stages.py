"""M4-6 CRM 种子：默认销售阶段与线索来源。"""
from django.db import migrations

STAGES = [
    # code, name, sort_order, probability, is_won, is_lost, description
    ('lead', '线索确认', 10, 5, False, False, '线索初步接洽'),
    ('qualified', '需求确认', 20, 20, False, False, '完成 BANT 资格确认'),
    ('proposal', '方案报价', 30, 50, False, False, '已提交方案/报价'),
    ('negotiation', '商务谈判', 40, 75, False, False, '价格与合同条款谈判'),
    ('won', '赢单', 90, 100, True, False, '商机赢单'),
    ('lost', '输单', 99, 0, False, True, '商机输单'),
]

SOURCES = [
    # code, name, description
    ('web', '官网', '官网表单'),
    ('phone', '电话', '电话咨询'),
    ('referral', '转介绍', '老客户/伙伴转介绍'),
    ('campaign', '营销活动', '市场活动获客'),
    ('store', '门店', '线下门店'),
    ('other', '其他', '其他来源'),
]


def seed(apps, schema_editor):
    SalesStage = apps.get_model('crm', 'SalesStage')
    LeadSource = apps.get_model('crm', 'LeadSource')
    for code, name, sort_order, probability, is_won, is_lost, description in STAGES:
        SalesStage.objects.update_or_create(
            code=code,
            defaults={
                'name': name, 'sort_order': sort_order, 'probability': probability,
                'is_won': is_won, 'is_lost': is_lost, 'description': description,
                'is_active': True,
            },
        )
    for code, name, description in SOURCES:
        LeadSource.objects.update_or_create(
            code=code,
            defaults={'name': name, 'description': description, 'is_active': True},
        )


def unseed(apps, schema_editor):
    apps.get_model('crm', 'SalesStage').objects.filter(
        code__in=[row[0] for row in STAGES]).delete()
    apps.get_model('crm', 'LeadSource').objects.filter(
        code__in=[row[0] for row in SOURCES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
