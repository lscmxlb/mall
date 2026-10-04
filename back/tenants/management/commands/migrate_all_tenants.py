from django.core.management.base import BaseCommand, CommandError

from tenants.models import Tenant
from tenants.services import migrate_tenant


class Command(BaseCommand):
    help = ('对所有租户库执行迁移（默认排除已归档）。灰度：先 --tenant <code> 跑单个，'
            '再不带参数全量；单个失败不中断，跑完汇总，排除故障后重跑即重试')

    def add_arguments(self, parser):
        parser.add_argument('--tenant', dest='tenants', action='append', metavar='CODE',
                            help='仅迁移指定租户（可重复；显式指定时不限状态）')

    def handle(self, *args, **options):
        codes = options['tenants'] or []
        qs = Tenant.objects.order_by('id')
        if codes:
            qs = qs.filter(code__in=codes)
            missing = sorted(set(codes) - set(qs.values_list('code', flat=True)))
            if missing:
                raise CommandError(f'租户不存在：{", ".join(missing)}')
            verbosity = options['verbosity']
        else:
            qs = qs.exclude(status=Tenant.Status.ARCHIVED)
            verbosity = 0

        tenants = list(qs)
        if not tenants:
            self.stdout.write('没有需要迁移的租户。')
            return

        ok, failed = [], []
        for tenant in tenants:
            self.stdout.write(f'→ {tenant.code}（{tenant.db_name}，{tenant.status}）')
            try:
                migrate_tenant(tenant, verbosity=verbosity)
                ok.append(tenant.code)
            except Exception as exc:
                failed.append(tenant.code)
                self.stderr.write(self.style.ERROR(f'  {tenant.code} 迁移失败：{exc}'))

        self.stdout.write(self.style.SUCCESS(f'成功 {len(ok)} 个：{", ".join(ok) or "（无）"}'))
        if failed:
            raise CommandError(
                f'失败 {len(failed)} 个：{", ".join(failed)}。排除故障后重跑本命令（可加 --tenant 逐个重试）'
            )
