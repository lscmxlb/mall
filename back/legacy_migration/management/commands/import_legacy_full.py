"""全量导入旧 crmeb 水业务数据。"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from legacy_migration.full_services import import_legacy_full


class Command(BaseCommand):
    help = '全量导入旧系统主数据、订单、配送、四本账、分销与分账'

    def add_arguments(self, parser):
        parser.add_argument('--dump', required=True, help='mysqldump 文件路径（支持 .gz）')
        parser.add_argument('--dry-run', action='store_true', help='事务内执行后回滚')
        parser.add_argument('--strict', action='store_true', help='遇到无法映射的数据立即失败')
        parser.add_argument('--report', help='JSON 报告输出路径')

    def handle(self, *args, **options):
        dump = Path(options['dump'])
        if not dump.exists():
            raise CommandError(f'文件不存在：{dump}')
        report = import_legacy_full(
            dump,
            strict=options['strict'],
            dry_run=options['dry_run'],
        )
        if options['report']:
            Path(options['report']).write_text(
                json.dumps(report, ensure_ascii=False, indent=2, default=str),
                encoding='utf-8',
            )
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, default=str))
