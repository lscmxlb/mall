from django.db import migrations

from users.i18n_defaults import EXTRA_MESSAGES, MODULE_BY_MESSAGE


def seed_legacy_admin_messages(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    Translation = apps.get_model('users', 'Translation')

    language = Language.objects.filter(code='en-US').first()
    if language is None:
        return
    for source, target in EXTRA_MESSAGES.items():
        key, _ = TranslationKey.objects.get_or_create(
            key=source,
            defaults={'module': MODULE_BY_MESSAGE.get(source, 'common')},
        )
        Translation.objects.update_or_create(
            key=key, language=language, defaults={'value': target},
        )


def unseed_legacy_admin_messages(apps, schema_editor):
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key='多语言管理').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0012_seed_i18n_mini_runtime'),
    ]

    operations = [
        migrations.RunPython(seed_legacy_admin_messages, unseed_legacy_admin_messages),
    ]
