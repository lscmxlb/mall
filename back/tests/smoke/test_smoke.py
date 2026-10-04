"""Phase 0 冒烟测试：不依赖数据库，验证框架可启动与关键约定未被破坏。"""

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
