"""移动 ERP 基座 API（M5-3）。

面向 uniapp 移动端的一次性引导与轻量接口：

- ``GET /api/mobile/bootstrap/``：登录用户、租户、角色、权限键、数据范围、
  菜单树、待办角标与功能开关（按权限键推导）。
- ``GET /api/mobile/badges/``：工作台轮询用的角标计数。
- ``GET /api/mobile/scan/resolve/?code=``：扫码内容解析为物料/批次/库位/
  仓库/订单/工单，并附带前端路由提示。

权限口径与 PC 端一致：复用 roles 的三段式权限键与数据范围。
"""
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from roles.models import DataScope, Role
from roles.services import (
    user_data_scope,
    user_menu_tree,
    user_permission_keys,
)

DATA_SCOPE_LABELS = dict(DataScope.choices)

FEATURE_KEYS = ('approvals', 'inventory', 'reports', 'tickets', 'inout', 'scan')


def _tenant_payload(request):
    tenant = getattr(request, 'tenant', None)
    if tenant is None:
        return None
    return {
        'code': tenant.code,
        'name': tenant.name,
        'status': tenant.status,
        'status_display': tenant.get_status_display(),
    }


def _user_payload(user):
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'is_superuser': user.is_superuser,
        'is_staff': user.is_staff,
    }


def _roles_payload(user):
    rows = (
        Role.objects.filter(status=True, user_links__user=user)
        .order_by('sort_order', 'id')
        .values('id', 'role_code', 'name', 'data_scope')
    )
    return [
        {
            **row,
            'data_scope_display': DATA_SCOPE_LABELS.get(
                row['data_scope'], row['data_scope'],
            ),
        }
        for row in rows
    ]


def _features(user, permission_keys):
    """按权限键首段推导移动端可用模块；超管全开。"""
    if user.is_superuser:
        return {key: True for key in FEATURE_KEYS}

    keys = tuple(permission_keys)

    def any_prefix(*prefixes):
        return any(key.startswith(prefix) for key in keys for prefix in prefixes)

    approvals = any_prefix('workflow:approval')
    inventory = any_prefix('warehouse:', 'batch:')
    # 经营报表：配置化仪表盘之外，销售/采购/财务/库存主管也可看业务 KPI
    reports = any_prefix(
        'performance:', 'perf:', 'data_visualization:', 'warehouse:',
    ) or any(
        key in keys for key in (
            'accounting:report:view', 'sales:order:view', 'purchase:order:view',
        )
    )
    tickets = any_prefix('request:ticket')
    inout = any_prefix('warehouse:inout')
    return {
        'approvals': approvals,
        'inventory': inventory,
        'reports': reports,
        'tickets': tickets,
        'inout': inout,
        'scan': approvals or inventory or tickets or inout,
    }


def _badge_counts(user, features):
    from interaction.models import Message

    counts = {
        'approvals': 0,
        'messages': Message.objects.filter(user=user, is_read=False).count(),
        'tickets': 0,
    }
    if features['approvals']:
        from workflow.models import ApprovalAssignment

        counts['approvals'] = ApprovalAssignment.objects.filter(
            assigned_to=user, status='pending',
        ).count()
    if features['tickets']:
        from request.models import Request

        counts['tickets'] = Request.objects.filter(
            assigned_to=user, status__in=('new', 'in_progress'),
        ).count()
    counts['todo_total'] = counts['approvals'] + counts['tickets']
    return counts


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def bootstrap(request):
    """移动 ERP 启动引导：身份、租户、权限、菜单与角标一次取齐。"""
    user = request.user
    keys = user_permission_keys(user)
    data_scope = user_data_scope(user)
    features = _features(user, keys)
    return Response({
        'user': _user_payload(user),
        'tenant': _tenant_payload(request),
        'roles': _roles_payload(user),
        'permission_keys': sorted(keys),
        'data_scope': data_scope,
        'data_scope_display': DATA_SCOPE_LABELS.get(data_scope, data_scope),
        'menu_tree': user_menu_tree(user, getattr(request, 'tenant', None)),
        'badges': _badge_counts(user, features),
        'features': features,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def badges(request):
    """待办角标：待审审批 / 未读消息 / 我的工单。"""
    user = request.user
    features = _features(user, user_permission_keys(user))
    return Response(_badge_counts(user, features))


# ---------------------------------------------------------------- 扫码解析

def _sku_result(sku):
    product = sku.product
    return {
        'type': 'sku',
        'type_label': '物料 / SKU',
        'title': product.title,
        'subtitle': f'SKU {sku.code}',
        'route': f'/pages/erp/inventory/stock?sku_id={sku.id}',
        'data': {
            'sku_id': sku.id,
            'sku_code': sku.code,
            'barcode': sku.barcode,
            'product_id': product.id,
            'product_title': product.title,
            'track_lot': bool(product.track_lot),
            'track_serial': bool(product.track_serial),
            'uom': getattr(product.uom, 'name', '') if product.uom_id else '',
        },
    }


def _lot_result(lot):
    sku = lot.sku
    return {
        'type': 'lot',
        'type_label': '批次',
        'title': f'{sku.product.title} · 批次 {lot.code}',
        'subtitle': f'SKU {sku.code}',
        'route': f'/pages/erp/inventory/stock?lot_id={lot.id}',
        'data': {
            'lot_id': lot.id,
            'lot_code': lot.code,
            'sku_id': sku.id,
            'sku_code': sku.code,
            'product_title': sku.product.title,
            'track_lot': bool(sku.product.track_lot),
            'track_serial': bool(sku.product.track_serial),
            'uom': getattr(sku.product.uom, 'name', '') if sku.product.uom_id else '',
            'expiry_date': lot.expiry_date.isoformat() if lot.expiry_date else None,
            'status': lot.status,
            'status_display': lot.get_status_display(),
        },
    }


def _locator_result(locator):
    warehouse = locator.warehouse
    return {
        'type': 'locator',
        'type_label': '库位',
        'title': f'{warehouse.name} / {locator.name or locator.code}',
        'subtitle': f'{warehouse.code}/{locator.code}',
        'route': f'/pages/erp/inventory/stock?locator_id={locator.id}',
        'data': {
            'locator_id': locator.id,
            'locator_code': locator.code,
            'locator_name': locator.name,
            'warehouse_id': warehouse.id,
            'warehouse_code': warehouse.code,
            'warehouse_name': warehouse.name,
        },
    }


def _warehouse_result(warehouse):
    return {
        'type': 'warehouse',
        'type_label': '仓库',
        'title': warehouse.name,
        'subtitle': warehouse.code,
        'route': f'/pages/erp/inventory/stock?warehouse_id={warehouse.id}',
        'data': {
            'warehouse_id': warehouse.id,
            'warehouse_code': warehouse.code,
            'warehouse_name': warehouse.name,
        },
    }


def _order_result(order):
    return {
        'type': 'order',
        'type_label': '商城订单',
        'title': order.order_number,
        'subtitle': f'订单 · {order.get_status_display()}',
        'route': f'/pages/order/detail?id={order.id}',
        'data': {
            'order_id': order.id,
            'order_number': order.order_number,
            'status': order.status,
            'status_display': order.get_status_display(),
            'final_amount': str(order.final_amount),
        },
    }


def _ticket_result(ticket):
    return {
        'type': 'ticket',
        'type_label': '服务工单',
        'title': f'{ticket.code} · {ticket.summary}',
        'subtitle': f'工单 · {ticket.get_status_display()}',
        'route': f'/pages/erp/tickets/detail?id={ticket.id}',
        'data': {
            'ticket_id': ticket.id,
            'code': ticket.code,
            'summary': ticket.summary,
            'status': ticket.status,
            'status_display': ticket.get_status_display(),
            'priority': ticket.priority,
            'priority_display': ticket.get_priority_display(),
        },
    }


def _resolve_code(code):
    """按 物料 → 批次 → 库位 → 仓库 → 订单 → 工单 的顺序解析。"""
    from products.models import Sku
    from warehouse.models import Locator, Lot, Warehouse

    sku = (
        Sku.objects.select_related('product')
        .filter(Q(barcode=code) | Q(code=code))
        .first()
    )
    if sku:
        return _sku_result(sku)

    lot = (
        Lot.objects.select_related('sku', 'sku__product')
        .filter(code=code)
        .order_by('-created_at')
        .first()
    )
    if lot:
        return _lot_result(lot)

    locator = None
    if '/' in code:
        wh_code, loc_code = code.split('/', 1)
        locator = (
            Locator.objects.select_related('warehouse')
            .filter(warehouse__code=wh_code, code=loc_code, is_active=True)
            .first()
        )
    if locator is None:
        locator = (
            Locator.objects.select_related('warehouse')
            .filter(code=code, is_active=True)
            .order_by('-is_default', 'id')
            .first()
        )
    if locator:
        return _locator_result(locator)

    warehouse = Warehouse.objects.filter(code=code, is_active=True).first()
    if warehouse:
        return _warehouse_result(warehouse)

    from orders.models import Order

    order = Order.objects.filter(order_number=code).first()
    if order:
        return _order_result(order)

    from request.models import Request

    ticket = Request.objects.filter(code=code).first()
    if ticket:
        return _ticket_result(ticket)

    return {
        'type': 'unknown',
        'type_label': '未识别',
        'title': code,
        'subtitle': '未找到匹配的物料 / 批次 / 库位 / 仓库 / 订单 / 工单',
        'route': None,
        'data': {'code': code},
    }


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def scan_resolve(request):
    """扫码解析：仅对持有审批/库存/工单相关权限的 ERP 账号开放。"""
    features = _features(request.user, user_permission_keys(request.user))
    if not (
        request.user.is_superuser
        or features['inventory']
        or features['approvals']
        or features['tickets']
        or features['inout']
    ):
        return Response(
            {'detail': '无移动 ERP 扫码权限'},
            status=status.HTTP_403_FORBIDDEN,
        )
    code = (request.GET.get('code') or '').strip()
    if not code:
        return Response(
            {'error': '请提供扫码内容 code'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    result = _resolve_code(code)
    result['code'] = code
    return Response(result)