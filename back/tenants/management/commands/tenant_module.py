from django.core.management.base import BaseCommand, CommandError

from tenants.models import ModuleRegistry, Tenant, TenantModule
from tenants.services import enabled_module_codes


class Command(BaseCommand):
    help = '查看/切换租户模块开关：tenant_module <code> [module] [on|off]；不带 module 时列出全部模块状态'

    def add_arguments(self, parser):
        parser.add_argument('code', help='租户编码')
        parser.add_argument('module', nargs='?', help='模块码（purchase/production/finance/mall/media/store/warehouse）')
        parser.add_argument('state', nargs='?', choices=['on', 'off'], help='开/关')

    def handle(self, *args, **options):
        tenant = Tenant.objects.filter(code=options['code']).first()
        if tenant is None:
            raise CommandError(f'租户不存在：{options["code"]}')
        module_code = options['module']
        state = options['state']

        if module_code is None:
            effective = enabled_module_codes(tenant)
            overrides = dict(
                TenantModule.objects.filter(tenant=tenant).values_list('module__code', 'enabled')
            )
            self.stdout.write(f'租户 {tenant.code} 模块状态：')
            for module in ModuleRegistry.objects.order_by('sort', 'code'):
                mark = 'on ' if module.code in effective else 'off'
                source = '租户覆盖' if module.code in overrides else '默认  '
                self.stdout.write(f'  [{mark}] {module.code:<10} {module.name}（{source}）')
            return

        if state is None:
            raise CommandError('指定模块时必须带状态：on 或 off')
        module = ModuleRegistry.objects.filter(code=module_code).first()
        if module is None:
            raise CommandError(f'模块不存在：{module_code}')

        enabled = state == 'on'
        TenantModule.objects.update_or_create(
            tenant=tenant, module=module, defaults={'enabled': enabled}
        )
        self.stdout.write(self.style.SUCCESS(f'{tenant.code} 模块 {module_code} → {state}（即时生效）'))
