"""订单电子合同网关（PLG-5）：大鸿签插件桥接——发起签署 / 状态同步 / 撤销。

- 插件启用（TenantPlugin.status == enabled）时经 invoke_plugin 调用，未启用抛业务错误；
- 合同状态由回调（SIGN_COMPLETED 等）或主动同步落地，签署链接供租户转交客户（H5 直开/小程序 webview）；
- request.tenant 由 TenantRoutingMiddleware 注入；无租户上下文（如单元测试）按未启用处理。
"""
from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status

from .models import OrderContract

PLUGIN_CODE = 'ehq_sign'
ACTIVE_STATUSES = ('created', 'signing', 'signed')


def ehq_plugin_enabled(tenant):
    return tenant_plugin_status(tenant, PLUGIN_CODE) == TenantPlugin.Status.ENABLED


def latest_contract(order):
    return order.contracts.order_by('-id').first()


def _signer_defaults(order):
    mall = getattr(order, 'mall', None)
    return (
        (getattr(mall, 'receiver_name', '') or '').strip(),
        (getattr(mall, 'receiver_phone', '') or '').strip(),
    )


def create_order_contract(order, request, *, title='', signer_name='', signer_phone=''):
    """发起签署。返回新创建的 OrderContract；未启用/已有生效合同/缺签署人抛 ServicePluginError。"""
    tenant = getattr(request, 'tenant', None)
    if not ehq_plugin_enabled(tenant):
        raise ServicePluginError('该店铺未开通电子签')
    existing = order.contracts.filter(status__in=ACTIVE_STATUSES).order_by('-id').first()
    if existing is not None:
        raise ServicePluginError(f'该订单已有生效合同（{existing.get_status_display()}）')

    default_name, default_phone = _signer_defaults(order)
    signer_name = (signer_name or default_name).strip()
    signer_phone = (signer_phone or default_phone).strip()
    if not signer_name or not signer_phone:
        raise ServicePluginError('缺少签署人信息（signer_name / signer_phone）')
    title = (title or f'销售合同 {order.order_number}').strip()

    result = invoke_plugin(tenant, PLUGIN_CODE, 'create_contract', {
        'order_no': order.order_number,
        'title': title,
        'signer_name': signer_name,
        'signer_phone': signer_phone,
        'notify_url': request.build_absolute_uri(f'/api/service-plugins/callback/{PLUGIN_CODE}/'),
    })
    return OrderContract.objects.create(
        order=order,
        contract_no=result.get('contract_no') or '',
        title=title,
        status=result.get('status') or 'created',
        sign_url=result.get('sign_url') or '',
        signer_name=signer_name,
        signer_phone=signer_phone,
        created_by=request.user if getattr(request.user, 'is_authenticated', False) else None,
    )


def sync_order_contract(contract, request):
    """主动查询合同状态并落地。返回更新后的 contract。"""
    tenant = getattr(request, 'tenant', None)
    if not ehq_plugin_enabled(tenant):
        raise ServicePluginError('该店铺未开通电子签')
    result = invoke_plugin(tenant, PLUGIN_CODE, 'query_contract', {
        'contract_no': contract.contract_no,
    })
    status = result.get('status') or contract.status
    fields = []
    if status != contract.status:
        contract.status = status
        fields.append('status')
    sign_url = result.get('sign_url') or ''
    if sign_url and sign_url != contract.sign_url:
        contract.sign_url = sign_url
        fields.append('sign_url')
    if status == 'signed' and contract.signed_at is None:
        from django.utils import timezone

        contract.signed_at = timezone.now()
        fields.append('signed_at')
    if fields:
        contract.save(update_fields=fields + ['updated_at'])
    return contract


def revoke_order_contract(contract, request):
    """撤销合同（仅签署前：created/signing）。返回更新后的 contract。"""
    tenant = getattr(request, 'tenant', None)
    if not ehq_plugin_enabled(tenant):
        raise ServicePluginError('该店铺未开通电子签')
    if contract.status not in ('created', 'signing'):
        raise ServicePluginError('仅签署前的合同可撤销')
    invoke_plugin(tenant, PLUGIN_CODE, 'revoke_contract', {
        'contract_no': contract.contract_no,
    })
    contract.status = 'revoked'
    contract.save(update_fields=['status', 'updated_at'])
    return contract
