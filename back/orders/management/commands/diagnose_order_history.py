from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Count

from orders.models import Order, OrderItem
from water.models import TicketAccount, WaterProductConfig


class Command(BaseCommand):
    help = '只读诊断历史订单可见性与订单行完整性（不修改任何数据）'

    def add_arguments(self, parser):
        parser.add_argument('--user', default='', help='按用户名检查该后台账号可见的订单数')
        parser.add_argument('--limit', type=int, default=10, help='每类问题展示的订单号数量')

    def handle(self, *args, **options):
        limit = max(options['limit'], 0)
        total = Order.objects.count()
        no_user = Order.objects.filter(user__isnull=True)
        no_org = Order.objects.filter(org__isnull=True)
        no_items = Order.objects.annotate(item_count=Count('items')).filter(item_count=0)
        total_items = OrderItem.objects.count()
        item_no_product = OrderItem.objects.filter(product__isnull=True)
        item_no_sku = OrderItem.objects.filter(sku__isnull=True)

        self.stdout.write('== 历史订单诊断（只读） ==')
        self._line('订单总数', total)
        self._line('无下单用户', no_user.count())
        self._line('无归属组织', no_org.count())
        self._line('无商品明细', no_items.count())
        self._line('订单行总数', total_items)
        self._line('订单行缺产品', item_no_product.count())
        self._line('订单行缺 SKU', item_no_sku.count())
        self._line('订单行缺基础水种快照', OrderItem.objects.filter(base_product__isnull=True).count())
        self._line('订单行缺水业务快照', OrderItem.objects.filter(water_snapshot={}).count())
        self._line(
            '促销套餐未归属基础水种',
            WaterProductConfig.objects.filter(water_type=2, base_product__isnull=True).count(),
        )
        self._line(
            '水票账户仍挂在套餐商品',
            TicketAccount.objects.filter(product__water_config__water_type=2).count(),
        )

        self._samples('无下单用户', no_user, limit)
        self._samples('无归属组织', no_org, limit)
        self._samples('无商品明细', no_items, limit)

        username = options['user'].strip()
        if username:
            user = get_user_model().objects.filter(username=username).first()
            if user is None:
                self.stdout.write(self.style.WARNING(f'账号不存在：{username}'))
                return
            visible = Order.objects.for_user(user)
            self.stdout.write('')
            self.stdout.write(f'== 账号 {username}（id={user.pk}）可见性 ==')
            self._line('is_superuser', int(bool(user.is_superuser)))
            self._line('可见订单数', visible.count())
            self._line('其中无归属组织', visible.filter(org__isnull=True).count())
            self._line('其中无下单用户', visible.filter(user__isnull=True).count())
            self._line('本人订单数', Order.objects.filter(user=user).count())

    def _line(self, label, value):
        self.stdout.write(f'{label}: {value}')

    def _samples(self, label, queryset, limit):
        if limit <= 0 or not queryset.exists():
            return
        numbers = list(queryset.order_by('-id').values_list('order_number', flat=True)[:limit])
        self.stdout.write(f'{label}示例: {", ".join(numbers)}')