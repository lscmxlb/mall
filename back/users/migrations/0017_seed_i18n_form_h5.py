from django.db import migrations

from users.i18n_defaults import EXTRA_MESSAGES, MODULE_BY_MESSAGE
from users.i18n_form_h5 import FORM_H5_MESSAGES


def seed_form_h5_messages(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    Translation = apps.get_model('users', 'Translation')

    language = Language.objects.filter(code='en-US').first()
    if language is None:
        return
    sources = set(FORM_H5_MESSAGES) | {'请填写{label}'}
    for source in sources:
        target = EXTRA_MESSAGES.get(source) or FORM_H5_MESSAGES.get(source)
        if not target:
            continue
        key, _ = TranslationKey.objects.get_or_create(
            key=source,
            defaults={'module': MODULE_BY_MESSAGE.get(source, 'h5')},
        )
        Translation.objects.update_or_create(
            key=key, language=language, defaults={'value': target},
        )


def unseed_form_h5_messages(apps, schema_editor):
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key='提交表单').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0016_seed_i18n_admin_p3'),
    ]

    operations = [
        migrations.RunPython(seed_form_h5_messages, unseed_form_h5_messages),
    ]
