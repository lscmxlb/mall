from django.core.management.base import BaseCommand, CommandError

from tenants.models import Tenant
from tenants.services import set_tenant_status


class Command(BaseCommand):
    help = '变更租户状态（active 恢复 / suspended 停服 / archived 归档，数据保留）并清除路由缓存'

    def add_arguments(self, parser):
        parser.add_argument('code')
        parser.add_argument('status', choices=[choice.value for choice in Tenant.Status])

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(code=options['code']).first()
        if tenant is None:
            raise CommandError(f'租户不存在：{options["code"]}')
        old = tenant.status
        set_tenant_status(tenant, options['status'])
        self.stdout.write(self.style.SUCCESS(f'{tenant.code}：{old} → {tenant.status}'))
        if tenant.status == Tenant.Status.ARCHIVED:
            self.stdout.write(f'  数据保留在 {tenant.db_name}，清理/冷备需人工执行。')
        self.stdout.write('  提示：运行中的服务进程内有最长 60s 的路由缓存延迟。')
