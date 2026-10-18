from django.db import migrations

from users.i18n_defaults import EXTRA_MESSAGES, MODULE_BY_MESSAGE
from users.i18n_admin_extra import ADMIN_P3_MESSAGES


def seed_plugin_catalog_messages(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    Translation = apps.get_model('users', 'Translation')

    language = Language.objects.filter(code='en-US').first()
    if language is None:
        return
    for source in ADMIN_P3_MESSAGES:
        target = EXTRA_MESSAGES.get(source)
        if not target:
            continue
        key, _ = TranslationKey.objects.get_or_create(
            key=source,
            defaults={'module': MODULE_BY_MESSAGE.get(source, 'admin')},
        )
        Translation.objects.update_or_create(
            key=key, language=language, defaults={'value': target},
        )


def unseed_plugin_catalog_messages(apps, schema_editor):
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key='抖音小店').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0017_seed_i18n_form_h5'),
    ]

    operations = [
        migrations.RunPython(seed_plugin_catalog_messages, unseed_plugin_catalog_messages),
    ]
