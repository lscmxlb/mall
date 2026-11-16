"""M4-8 工单类型种子：IT 支持 / 售后工单 / 通用请求。"""
from django.db import migrations

TYPES = [
    ('IT', 'IT 支持', 4, 48, True, '系统/设备/账号问题'),
    ('AFTERSALE', '售后工单', 2, 24, True, '商城售后转服务工单'),
    ('GENERAL', '通用请求', 8, 72, True, '其他服务请求'),
]


def seed_types(apps, schema_editor):
    RequestType = apps.get_model('request', 'RequestType')
    for code, name, response_hours, resolve_hours, auto_escalate, description in TYPES:
        RequestType.objects.update_or_create(
            code=code,
            defaults={
                'name': name, 'response_hours': response_hours,
                'resolve_hours': resolve_hours, 'auto_escalate': auto_escalate,
                'description': description, 'is_active': True,
            },
        )


def unseed_types(apps, schema_editor):
    RequestType = apps.get_model('request', 'RequestType')
    RequestType.objects.filter(code__in=[row[0] for row in TYPES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('request', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_types, unseed_types),
    ]
