"""平台数据看板回归测试（2026-11-16 dev 环境实测缺陷修复）。

覆盖缺陷：
- BUG-001 类目分布 500（`product__category` 字段不存在，Product 只有 M2M `categories`）
- BUG-002 概览缺 total_users / total_reviews，前端「用户数/评价数」卡恒为 0
- BUG-003 商户排名行缺 order_count/gmv/avg_rating/status，前端表格四列无数据
- BUG-004 `time_range=all` 被静默回落成近 7 天，历史数据显示不出来
- BUG-006 storage 路由重复前缀，`/api/storage/admin/files/` 404
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from merchants.models import Merchant
from orders.models import Channel, Order, OrderItem
from products.models import Category, Product, Sku

User = get_user_model()


def _merchant(code='WH-DASH-1', name='看板入驻商'):
    return Merchant.objects.create(code=code, name=name, status='approved')


def _product_with_category(title='看板商品', slug='dash-product', cat_name='家居生活'):
    category, _ = Category.objects.get_or_create(name=cat_name)
    product = Product.objects.create(title=title, slug=slug, content='测试内容', status='published')
    product.categories.add(category)
    sku = Sku.objects.create(product=product, code=f'SKU-{slug}', price=Decimal('10.00'), is_active=True)
    return product, sku


def _order(user, merchant, number, days_ago=0, status='delivered', **kwargs):
    channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
    order = Order.objects.create(
        user=user, merchant=merchant, channel=channel, order_number=number,
        status=status, total_amount=Decimal('100.00'), final_amount=Decimal('100.00'), **kwargs
    )
    if days_ago:
        # created_at 是 auto_now_add，测试里直接改字段后 save（不触发更新覆盖）
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        order.refresh_from_db()
    return order


class PlatformDashboardApiTest(TestCase):
    """看板六个接口的响应契约（前端 Dashboard.tsx 依赖这些键名）。"""

    def setUp(self):
        self.admin = User.objects.create_user(
            username='dash_admin', password='x', is_staff=True, is_superuser=True
        )
        self.client.force_login(self.admin)
        self.merchant = _merchant()
        self.product, self.sku = _product_with_category()
        # 400 天前的订单：只有 time_range=all 才应统计到
        self.old_order = _order(self.admin, self.merchant, 'DASH-OLD', days_ago=400)
        OrderItem.objects.create(
            order=self.old_order, product=self.product, sku=self.sku,
            quantity=1, unit_price=Decimal('100.00'), total_price=Decimal('100.00'),
            sku_code=self.sku.code, product_name=self.product.title,
        )
        # 近期订单：默认 7 天窗口内
        self.new_order = _order(self.admin, self.merchant, 'DASH-NEW')
        OrderItem.objects.create(
            order=self.new_order, product=self.product, sku=self.sku,
            quantity=2, unit_price=Decimal('50.00'), total_price=Decimal('100.00'),
            sku_code=self.sku.code, product_name=self.product.title,
        )

    def _get(self, path, params=None):
        return self.client.get(f'/api/data-visualization/dashboard/{path}', params or {})

    def test_category_distribution_no_field_error(self):
        """BUG-001：类目分布不得因 product__category 不存在而 500。"""
        for metric in ('orders', 'revenue'):
            resp = self._get('platform/category-distribution/', {'metric': metric, 'time_range': 'all'})
            self.assertEqual(resp.status_code, 200, resp.data)
            rows = resp.data['distribution']
            self.assertTrue(rows)
            self.assertIn('家居生活', [r['category'] for r in rows])
            self.assertIn('total' if metric == 'revenue' else 'count', rows[0])

    def test_overview_exposes_card_fields(self):
        """BUG-002：概览需带前端两张卡所需的 total_users / total_reviews。"""
        resp = self._get('platform/overview/', {'time_range': 'all'})
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        for key in ('gmv', 'total_orders', 'total_merchants', 'platform_commission',
                    'total_refunds', 'avg_rating', 'total_users', 'total_reviews'):
            self.assertIn(key, data)
        self.assertEqual(data['total_users'], User.objects.count())
        self.assertEqual(data['total_reviews'], 0)

    def test_merchant_ranking_rows_have_table_columns(self):
        """BUG-003：排名行要带表格四列（订单数/GMV/评分/状态）。"""
        resp = self._get('platform/merchant-ranking/', {'time_range': 'all'})
        self.assertEqual(resp.status_code, 200)
        ranking = resp.data['ranking']
        self.assertEqual(len(ranking), 1)
        row = ranking[0]
        for key in ('id', 'name', 'value', 'order_count', 'gmv', 'avg_rating', 'status'):
            self.assertIn(key, row)
        self.assertEqual(row['name'], '看板入驻商')
        self.assertEqual(row['order_count'], 2)
        self.assertEqual(row['gmv'], 200.0)  # 两笔 delivered 订单各 100
        self.assertEqual(row['value'], row['gmv'])

    def test_time_range_all_includes_old_orders(self):
        """BUG-004：time_range=all 必须统计全量，而不是回落近 7 天。"""
        short = self._get('platform/overview/', {'time_range': 'last_7_days'}).data
        full = self._get('platform/overview/', {'time_range': 'all'}).data
        self.assertEqual(short['total_orders'], 1)
        self.assertEqual(full['total_orders'], 2)
        trend = self._get('platform/order-trend/', {'time_range': 'all'}).data['trend']
        self.assertTrue(any(p['order_count'] for p in trend))

    def test_unknown_time_range_still_defaults_to_seven_days(self):
        """未知取值保持旧口径（7 天），避免影响既有调用方。"""
        resp = self._get('platform/overview/', {'time_range': 'nonsense'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['total_orders'], 1)


class StorageUrlTest(TestCase):
    """BUG-006：storage 路由不得重复 app 前缀。"""

    def test_storage_admin_files_resolves_under_api_storage(self):
        self.assertEqual(reverse('file_list'), '/api/storage/admin/files/')
        self.assertEqual(reverse('file_create'), '/api/storage/admin/files/create/')
