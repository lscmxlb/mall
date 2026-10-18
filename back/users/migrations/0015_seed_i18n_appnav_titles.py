from django.db import migrations

from users.i18n_defaults import EXTRA_MESSAGES, MODULE_BY_MESSAGE


def seed_appnav_titles(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    Translation = apps.get_model('users', 'Translation')

    language = Language.objects.filter(code='en-US').first()
    if language is None:
        return
    for source in (
        '新增底部导航栏导航项',
        '编辑底部导航栏导航项',
        '新增首页导航导航项',
        '编辑首页导航导航项',
        '新增个人中心导航导航项',
        '编辑个人中心导航导航项',
    ):
        key, _ = TranslationKey.objects.get_or_create(
            key=source,
            defaults={'module': MODULE_BY_MESSAGE.get(source, 'admin')},
        )
        Translation.objects.update_or_create(
            key=key, language=language, defaults={'value': EXTRA_MESSAGES[source]},
        )


def unseed_appnav_titles(apps, schema_editor):
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key='新增底部导航栏导航项').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0014_seed_i18n_appnav'),
    ]

    operations = [
        migrations.RunPython(seed_appnav_titles, unseed_appnav_titles),
    ]
