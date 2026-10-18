"""从 JSON 导入多语言词典（源文案 → 译文）。"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from users.models_p3 import Language, Translation, TranslationKey


class Command(BaseCommand):
    help = '从 JSON 导入翻译词条；支持 {"源文案": "译文"} 或 {"messages": {...}}'

    def add_arguments(self, parser):
        parser.add_argument('source', help='JSON 文件路径')
        parser.add_argument('--locale', required=True, help='目标语言代码，如 en-US')
        parser.add_argument('--module', default='common', help='新词条所属模块')
        parser.add_argument('--dry-run', action='store_true', help='仅校验不写库')

    def handle(self, *args, **options):
        path = Path(options['source'])
        if not path.exists():
            raise CommandError(f'文件不存在：{path}')
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except json.JSONDecodeError as exc:
            raise CommandError(f'JSON 解析失败：{exc}')
        entries = raw.get('messages') if isinstance(raw, dict) and 'messages' in raw else raw
        if not isinstance(entries, dict):
            raise CommandError('JSON 需为 {源文案: 译文} 或 {messages: {源文案: 译文}}')

        language = Language.objects.filter(code__iexact=options['locale']).first()
        if language is None:
            raise CommandError(f'语言不存在：{options["locale"]}')

        created_keys = 0
        saved = 0
        with transaction.atomic():
            for source, value in entries.items():
                key_value = str(source).strip()
                if not key_value or len(key_value) > 500:
                    continue
                key, created = TranslationKey.objects.get_or_create(
                    key=key_value, defaults={'module': options['module']},
                )
                created_keys += int(created)
                Translation.objects.update_or_create(
                    key=key, language=language, defaults={'value': str(value or '')},
                )
                saved += 1
            if options['dry_run']:
                transaction.set_rollback(True)

        prefix = '[dry-run] ' if options['dry_run'] else ''
        self.stdout.write(
            f'{prefix}导入 {saved} 条，新建词条 {created_keys} 个，语言 {language.code}'
        )
