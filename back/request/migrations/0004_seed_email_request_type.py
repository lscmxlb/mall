"""M4-8 工单类型补种：邮件工单（邮件转工单默认类型）。"""
from django.db import migrations

TYPES = [
    ('EMAIL', '邮件工单', 4, 48, True, '外部邮件自动转服务工单'),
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
        ('request', '0003_request_email_from_request_email_message_id_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_types, unseed_types),
    ]
