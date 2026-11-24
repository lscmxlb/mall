"""导入旧 crmeb 后台管理员。"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from legacy_migration.admin_services import import_legacy_admins


class Command(BaseCommand):
    help = '导入旧系统后台管理员（保留 bcrypt 密码，统一授予租户管理员角色）'

    def add_arguments(self, parser):
        parser.add_argument('--dump', required=True, help='mysqldump 文件路径（支持 .gz）')
        parser.add_argument('--dry-run', action='store_true', help='事务内执行后回滚')
        parser.add_argument('--report', help='JSON 报告输出路径')

    def handle(self, *args, **options):
        dump = Path(options['dump'])
        if not dump.exists():
            raise CommandError(f'文件不存在：{dump}')
        try:
            report = import_legacy_admins(dump, dry_run=options['dry_run'])
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        if options['report']:
            Path(options['report']).write_text(
                json.dumps(report, ensure_ascii=False, indent=2, default=str),
                encoding='utf-8',
            )
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, default=str))
