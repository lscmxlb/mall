import json

from django.core.management.base import BaseCommand, CommandError

from legacy_migration.services import verify_water_ledgers


class Command(BaseCommand):
    help = '对账水业务四本账；可选与旧库 dump 逐账户核对'

    def add_arguments(self, parser):
        parser.add_argument('--dump', help='旧库 dump，提供后与旧库账户余额逐项核对')
        parser.add_argument('--user-map', help='CSV：旧uid,新用户ID（用于旧库核对）')
        parser.add_argument('--product-map', help='CSV：旧商品ID,新商品ID（用于旧库核对）')
        parser.add_argument('--report', help='将 JSON 报告写入指定路径')

    def handle(self, *args, **options):
        from .import_legacy_water_ledgers import _load_map

        try:
            report = verify_water_ledgers(
                options.get('dump'),
                user_map=_load_map(options.get('user_map')),
                product_map=_load_map(options.get('product_map')),
            )
        except (ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc

        if options.get('report'):
            with open(options['report'], 'w', encoding='utf-8') as fh:
                json.dump(report, fh, ensure_ascii=False, indent=2)
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        if report['errors']:
            raise CommandError(f"对账失败：{len(report['errors'])} 个错误")