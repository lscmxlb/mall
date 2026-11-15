from django.core.management.base import BaseCommand, CommandError

from tenants.models import Tenant
from tenants.services import provision_tenant


class Command(BaseCommand):
    help = '开通租户（幂等）：建档→建库迁移→管理员账号→绑定域名→置为 active'

    def add_arguments(self, parser):
        parser.add_argument('code', help='租户编码（slug）')
        parser.add_argument('--name', help='租户名称（新租户必填）')
        parser.add_argument('--db-name', help='库名（PG 默认 db_tenant_<code>，SQLite 默认 db_tenant_<code>.sqlite3；租户 #1 用基础库）')
        parser.add_argument('--domain', help='绑定域名（如 acme.localhost）')
        parser.add_argument('--admin-username', help='管理员账号（默认 <code>_admin）')
        parser.add_argument('--admin-password', help='管理员密码（默认随机生成并打印一次）')

    def handle(self, *args, **options):
        code = options['code']
        if not Tenant.objects.filter(code=code).exists() and not options['name']:
            raise CommandError('新租户必须指定 --name')
        try:
            tenant, notes = provision_tenant(
                code,
                name=options['name'],
                domain=options['domain'],
                db_name=options['db_name'],
                admin_username=options['admin_username'],
                admin_password=options['admin_password'],
            )
        except ValueError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(
            f'开通完成：{tenant.code}（{tenant.name}）状态={tenant.status} 库={tenant.db_name}'
        ))
        for note in notes:
            self.stdout.write(f'  - {note}')
