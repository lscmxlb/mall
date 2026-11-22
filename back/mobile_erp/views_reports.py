"""移动 ERP 经营报表关键指标（M5-4）。

面向手机的一屏式经营概览，不替代 PC 的配置化仪表盘：

- ``GET /api/mobile/reports/summary/?days=30``

按权限键只下发可见板块（销售/采购/应收应付/库存/审批/工单），金额与数量
均走各域已有的数据范围管理器（``for_user``），与 PC 列表口径一致。
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import F, Sum
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from roles.services import has_permission, user_permission_keys

from .views import _features

SALES_KEYS = ('sales:order:view', 'perf:report:view', 'accounting:report:view')
PURCHASE_KEYS = ('purchase:order:view', 'perf:report:view', 'accounting:report:view')
FINANCE_KEYS = ('accounting:report:view', 'finance:dunning:view')
INVENTORY_KEYS = (
    'warehouse:warehouse:view',
    'warehouse:inout:view',
    'warehouse:masterdata:view',
    'warehouse:stock_log:view',
    'warehouse:cost:view',
    'warehouse:replenish:view',
)
COST_KEYS = ('warehouse:cost:view',)

SALES_AMOUNT_STATUSES = (
    'confirmed', 'partial_delivered', 'delivered', 'invoiced', 'closed',
)
PURCHASE_AMOUNT_STATUSES = ('confirmed', 'partial_received', 'received')


def _has(user, keys):
    if user.is_superuser:
        return True
    return any(has_permission(user, key) for key in keys)


def _days(request):
    try:
        days = int(request.GET.get('days', 30))
    except (TypeError, ValueError):
        days = 30
    return min(max(days, 1), 365)


def _money(value):
    """金额统一输出两位小数字符串（SQLite 聚合可能丢失小数位）。"""
    amount = Decimal(value or 0)
    return str(amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _sum_amount(qs, field='total_amount'):
    return _money(qs.aggregate(total=Sum(field))['total'])


def _sales_section(user, start, today):
    from sales.models import SalesOrder

    base = SalesOrder.objects.for_user(user)
    period = base.filter(order_date__gte=start, order_date__lte=today)
    paid = period.filter(status__in=SALES_AMOUNT_STATUSES)
    trend_rows = (
        base.filter(
            order_date__gte=today - timedelta(days=6), order_date__lte=today,
            status__in=SALES_AMOUNT_STATUSES,
        )
        .values('order_date')
        .annotate(amount=Sum('total_amount'))
    )
    trend_map = {row['order_date']: _money(row['amount']) for row in trend_rows}
    trend = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        trend.append({'date': day.isoformat(), 'amount': trend_map.get(day, '0')})
    from django.db.models import Count

    status_rows = period.values('status').annotate(count=Count('id'))
    return {
        'amount': _sum_amount(paid),
        'count': paid.count(),
        'today_amount': _sum_amount(paid.filter(order_date=today)),
        'trend': trend,
        'by_status': {row['status']: row['count'] for row in status_rows},
    }


def _purchase_section(user, start, today):
    from purchase.models import PurchaseOrder

    base = PurchaseOrder.objects.for_user(user)
    period = base.filter(order_date__gte=start, order_date__lte=today)
    paid = period.filter(status__in=PURCHASE_AMOUNT_STATUSES)
    return {
        'amount': _sum_amount(paid),
        'count': paid.count(),
        'today_amount': _sum_amount(paid.filter(order_date=today)),
        'pending_receipt': base.filter(status__in=('confirmed', 'partial_received')).count(),
    }


def _finance_section(user, today):
    from finance.models import Payable, Receivable

    ar = Receivable.objects.for_user(user).filter(status__in=('unpaid', 'partial'))
    ar_agg = ar.aggregate(amount=Sum('amount'), received=Sum('received_amount'))
    ap = Payable.objects.for_user(user).filter(status__in=('unpaid', 'partial'))
    ap_agg = ap.aggregate(amount=Sum('amount'), paid=Sum('paid_amount'))
    ar_open = (ar_agg['amount'] or 0) - (ar_agg['received'] or 0)
    ap_open = (ap_agg['amount'] or 0) - (ap_agg['paid'] or 0)
    return {
        'receivable_outstanding': _money(ar_open),
        'receivable_count': ar.count(),
        'receivable_overdue': ar.filter(due_date__lt=today).count(),
        'payable_outstanding': _money(ap_open),
        'payable_count': ap.count(),
        'payable_overdue': ap.filter(due_date__lt=today).count(),
    }


def _inventory_section(user):
    from warehouse.models import Cost, Warehouse, WarehouseGoods

    goods = WarehouseGoods.objects.for_user(user)
    agg = goods.aggregate(
        quantity=Sum('quantity'),
        locked=Sum('locked_quantity'),
    )
    low_stock = goods.filter(min_quantity__gt=0, quantity__lte=F('min_quantity'))
    low_items = [
        {
            'id': row.id,
            'product_title': row.product.title,
            'sku_code': row.sku.code if row.sku_id else '',
            'warehouse_name': row.warehouse.name,
            'quantity': row.quantity,
            'min_quantity': row.min_quantity,
        }
        for row in low_stock.select_related('product', 'sku', 'warehouse')
        .order_by('quantity', 'id')[:8]
    ]
    stock_value = None
    if _has(user, COST_KEYS):
        visible_ids = Warehouse.objects.for_user(user).values_list('id', flat=True)
        stock_value = _money(
            Cost.objects.filter(warehouse_id__in=list(visible_ids))
            .aggregate(total=Sum('total_value'))['total']
        )
    stock_value_visible = stock_value is not None
    return {
        'total_quantity': agg['quantity'] or 0,
        'locked_quantity': agg['locked'] or 0,
        'available_quantity': (agg['quantity'] or 0) - (agg['locked'] or 0),
        'low_stock_count': low_stock.count(),
        'low_stock_items': low_items,
        'stock_value': stock_value,
        'stock_value_visible': stock_value_visible,
    }


def _approvals_section(user):
    from workflow.models import ApprovalAssignment

    return {
        'pending': ApprovalAssignment.objects.filter(
            assigned_to=user, status='pending',
        ).count(),
    }


def _tickets_section(user):
    from request import services as request_services
    from request.models import Request

    stats = request_services.ticket_stats()
    open_count = (
        stats['by_status'].get('new', 0) + stats['by_status'].get('in_progress', 0)
    )
    return {
        'open': open_count,
        'overdue': stats['overdue'],
        'mine': Request.objects.filter(
            assigned_to=user, status__in=('new', 'in_progress'),
        ).count(),
    }


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def report_summary(request):
    """移动端经营概览：按权限键裁剪板块。"""
    user = request.user
    features = _features(user, user_permission_keys(user))
    can_sales = _has(user, SALES_KEYS)
    can_purchase = _has(user, PURCHASE_KEYS)
    can_finance = _has(user, FINANCE_KEYS)
    can_inventory = features['inventory'] or _has(user, INVENTORY_KEYS)
    can_approvals = features['approvals']
    can_tickets = features['tickets']

    if not any((can_sales, can_purchase, can_finance,
                can_inventory, can_approvals, can_tickets)):
        return Response(
            {'detail': '无经营报表权限'},
            status=status.HTTP_403_FORBIDDEN,
        )

    days = _days(request)
    today = date.today()
    start = today - timedelta(days=days - 1)

    payload = {
        'generated_at': today.isoformat(),
        'period': {'days': days, 'start': start.isoformat(), 'end': today.isoformat()},
        'sections': [],
    }
    if can_sales:
        payload['sections'].append('sales')
        payload['sales'] = _sales_section(user, start, today)
    if can_purchase:
        payload['sections'].append('purchase')
        payload['purchase'] = _purchase_section(user, start, today)
    if can_finance:
        payload['sections'].append('finance')
        payload['finance'] = _finance_section(user, today)
    if can_inventory:
        payload['sections'].append('inventory')
        payload['inventory'] = _inventory_section(user)
    if can_approvals:
        payload['sections'].append('approvals')
        payload['approvals'] = _approvals_section(user)
    if can_tickets:
        payload['sections'].append('tickets')
        payload['tickets'] = _tickets_section(user)
    return Response(payload)
