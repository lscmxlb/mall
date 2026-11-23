import csv
import json

from django.core.management.base import BaseCommand, CommandError

from legacy_migration.services import import_water_ledgers


def _load_map(path):
    if not path:
        return {}
    mapping = {}
    with open(path, newline='', encoding='utf-8-sig') as fh:
        reader = csv.reader(fh)
        for row in reader:
            if len(row) < 2:
                continue
            legacy_id, target_id = row[0].strip(), row[1].strip()
            if not legacy_id or not target_id:
                continue
            if not legacy_id.isdigit() or not target_id.isdigit():
                continue
            mapping[legacy_id] = int(target_id)
    return mapping


class Command(BaseCommand):
    help = '从旧库 SQL dump 导入水票、押金、信用、欠桶四本账'

    def add_arguments(self, parser):
        parser.add_argument('--dump', required=True, help='旧库 mysqldump 文件路径')
        parser.add_argument('--user-map', help='CSV：旧uid,新用户ID（无表头）')
        parser.add_argument('--product-map', help='CSV：旧商品ID,新商品ID（无表头）')
        parser.add_argument('--store-map', help='CSV：旧门店ID,新门店ID（无表头）')
        parser.add_argument('--strict', action='store_true', help='遇缺失映射立即失败')
        parser.add_argument('--dry-run', action='store_true', help='事务内执行后回滚')
        parser.add_argument('--report', help='将 JSON 报告写入指定路径')

    def handle(self, *args, **options):
        try:
            result = import_water_ledgers(
                options['dump'],
                user_map=_load_map(options.get('user_map')),
                product_map=_load_map(options.get('product_map')),
                store_map=_load_map(options.get('store_map')),
                strict=options['strict'],
                dry_run=options['dry_run'],
            )
        except (ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc

        if options.get('report'):
            with open(options['report'], 'w', encoding='utf-8') as fh:
                json.dump(result, fh, ensure_ascii=False, indent=2)

        self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        if result['errors']:
            self.stderr.write(f"存在 {len(result['errors'])} 条未迁移记录")
        if result['dry_run']:
            self.stdout.write('dry-run：全部写入已回滚')