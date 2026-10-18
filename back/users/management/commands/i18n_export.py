"""导出多语言词典（源文案 → 译文）为 JSON。"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from users.models_p3 import Language, Translation


class Command(BaseCommand):
    help = '导出多语言词典为 JSON，供客户端静态资源或交付翻译使用'

    def add_arguments(self, parser):
        parser.add_argument('--locale', action='append', dest='locales', help='仅导出指定语言，可重复')
        parser.add_argument('--output', default='', help='输出文件路径；缺省输出到标准输出')

    def handle(self, *args, **options):
        languages = Language.objects.filter(is_active=True).order_by('sort_order', 'id')
        if options['locales']:
            languages = languages.filter(code__in=options['locales'])
        payload = {}
        for language in languages:
            messages = dict(
                Translation.objects.filter(language=language)
                .exclude(value='')
                .values_list('key__key', 'value')
            )
            payload[language.code] = {
                'name': language.name,
                'is_default': language.is_default,
                'messages': messages,
            }
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        if options['output']:
            Path(options['output']).write_text(text + '\n', encoding='utf-8')
            self.stdout.write(f'已导出 {len(payload)} 种语言到 {options["output"]}')
        else:
            self.stdout.write(text)
