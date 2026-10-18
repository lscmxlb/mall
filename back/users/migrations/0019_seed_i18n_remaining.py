from django.db import migrations

from users.i18n_defaults import EXTRA_MESSAGES, MODULE_BY_MESSAGE


def seed_remaining_messages(apps, schema_editor):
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


def unseed_remaining_messages(apps, schema_editor):
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key='全部分类').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0018_seed_i18n_plugin_catalog'),
    ]

    operations = [
        migrations.RunPython(seed_remaining_messages, unseed_remaining_messages),
    ]
