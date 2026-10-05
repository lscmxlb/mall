"""冒烟测试：不依赖数据库，验证框架可启动与关键约定未被破坏（Phase 0 起逐阶段扩展）。"""

from django.core.management import call_command


def test_django_check():
    call_command('check')


def test_control_plane_router():
    from django_project.db_routers import ControlPlaneRouter
    from products.models import Product
    from tenants.models import Tenant

    router = ControlPlaneRouter()
    assert router.db_for_read(Tenant) == 'control'
    assert router.db_for_write(Tenant) == 'control'
    assert router.db_for_read(Product) is None
    assert router.allow_migrate('control', 'tenants') is True
    assert router.allow_migrate('default', 'tenants') is False
    assert router.allow_migrate('control', 'roles') is True
    assert router.allow_migrate('default', 'roles') is True


def test_module_path_mapping():
    from tenants.modules import module_for_path

    assert module_for_path('/api/products/') == 'mall'
    assert module_for_path('/api/finance/accounting-profile/') == 'finance'
    assert module_for_path('/api/users/') is None


def test_console_urls_resolve():
    from django.urls import resolve

    assert resolve('/console/api/tenants/').view_name == 'console_tenant_list'
    assert resolve('/console/api/tenants/demo/modules/toggle/').view_name == 'console_tenant_module_toggle'


def test_phase2_urls_resolve():
    from django.urls import resolve

    assert resolve('/api/partners/').view_name == 'partner_list'
    assert resolve('/api/partners/1/update/').view_name == 'partner_update'
    assert resolve('/api/purchase/orders/').view_name == 'purchase_order_list'
    assert resolve('/api/purchase/orders/1/confirm/').view_name == 'purchase_order_confirm'
    assert resolve('/api/purchase/orders/1/receive/').view_name == 'purchase_order_receive'
    assert resolve('/api/finance/payables/').view_name == 'payable_list'
    assert resolve('/api/finance/payables/1/pay/').view_name == 'payable_pay'
    assert resolve('/api/workflow/approval-policies/').view_name == 'approval_policy_list'
    assert resolve('/api/workflow/approvals/1/approve/').view_name == 'approval_approve'
    assert resolve('/api/workflow/flows/').view_name == 'workflow_flow_list'


def test_phase2_domain_contracts():
    from finance.models import Payable
    from partners.models import BusinessPartner
    from purchase.models import PurchaseOrder
    from tenants.modules import module_for_path
    from workflow.models import ApprovalPolicy

    assert {c for c, _ in PurchaseOrder.Status.choices} == {
        'draft', 'confirmed', 'partial_received', 'received', 'cancelled'}
    assert {c for c, _ in Payable.Status.choices} == {'unpaid', 'partial', 'paid'}
    assert {c for c, _ in BusinessPartner.Type.choices} == {'supplier', 'customer', 'both'}
    assert dict(ApprovalPolicy.DOC_TYPE_CHOICES)['purchase_order'] == '采购单'
    assert module_for_path('/api/partners/') == 'purchase'
    assert module_for_path('/api/purchase/orders/') == 'purchase'
    assert module_for_path('/api/finance/payables/') == 'finance'
