"""导入旧 crmeb 商品分类并重建商品分类关系。"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from legacy_migration.category_services import import_legacy_store_categories


class Command(BaseCommand):
    help = '导入 eb_store_category 商品分类，按 eb_store_product_cate 重建商品分类关系'

    def add_arguments(self, parser):
        parser.add_argument('--dump', required=True, help='mysqldump 文件路径（支持 .gz）')
        parser.add_argument('--dry-run', action='store_true', help='事务内执行后回滚')
        parser.add_argument('--report', help='JSON 报告输出路径')

    def handle(self, *args, **options):
        dump = Path(options['dump'])
        if not dump.exists():
            raise CommandError(f'文件不存在：{dump}')
        report = import_legacy_store_categories(dump, dry_run=options['dry_run'])
        text = json.dumps(report, ensure_ascii=False, indent=2, default=str)
        if options['report']:
            Path(options['report']).write_text(text, encoding='utf-8')
        self.stdout.write(text)