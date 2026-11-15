"""数据权限（D14 + M0 组织维度）语义测试：for_user 四档 × 组织/部门双维。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import TestCase

from finance.models import Payable
from orders.models import Channel, Order
from partners.models import BusinessPartner
from purchase.models import PurchaseOrder
from users.models import AdminProfile
from warehouse.models import Warehouse

from . import services
from .data_scope import scope_kwargs, scope_ownership
from .models import DataScope, Department, Org, Role, RoleOrg, UserRole

User = get_user_model()


class DataScopeTestBase(TestCase):
    databases = {'default'}

    @classmethod
    def setUpTestData(cls):
        # 迁移 0017 已种入默认组织 HQ，复用作为测试总部（保证 default_org 兜底一致）
        cls.hq = Org.objects.get(code='HQ')
        cls.org_a = Org.objects.create(code='OA', name='华东公司')
        cls.org_b = Org.objects.create(code='OB', name='华南公司')

        cls.dept_root = Department.objects.create(org=cls.hq, name='总部采购部')
        cls.dept_child = Department.objects.create(
            org=cls.hq, parent=cls.dept_root, name='成本组',
        )
        cls.dept_other = Department.objects.create(org=cls.org_b, name='华南采购部')

        def make_user(username, dept=None, org=None, profile=True):
            user = User.objects.create_user(username=username, password='x')
            if profile:
                AdminProfile.objects.create(user=user, department=dept, org=org)
            return user

        cls.owner = make_user('owner')
        cls.u_self = make_user('u_self', cls.dept_root, cls.hq)
        cls.u_dept = make_user('u_dept', cls.dept_root, cls.hq)
        cls.u_below = make_user('u_below', cls.dept_root, cls.hq)
        cls.u_orggrant = make_user('u_orggrant', cls.dept_root, cls.hq)
        cls.u_nodept = make_user('u_nodept', None, None)
        cls.u_noorg = make_user('u_noorg', profile=False)
        cls.u_all = make_user('u_all', cls.dept_other, cls.org_b)
        cls.su = User.objects.create_superuser(
            username='root', password='x', email='root@example.com',
        )

        def grant(user, scope, orgs=()):
            role = Role.objects.create(
                role_code=f'role_{user.username}', name=user.username, data_scope=scope,
            )
            UserRole.objects.create(user=user, role=role)
            for org in orgs:
                RoleOrg.objects.create(role=role, org=org)

        grant(cls.u_self, DataScope.SELF)
        grant(cls.u_dept, DataScope.DEPARTMENT)
        grant(cls.u_below, DataScope.DEPARTMENT_BELOW)
        grant(cls.u_orggrant, DataScope.SELF, orgs=[cls.org_a])
        grant(cls.u_nodept, DataScope.DEPARTMENT)
        grant(cls.u_noorg, DataScope.SELF)
        grant(cls.u_all, DataScope.ALL)

        partner = BusinessPartner.objects.create(code='P-TEST', name='测试供应商')
        warehouse = Warehouse.objects.create(
            org=cls.hq, name='总部仓', code='WH-TEST', contact='张三', phone='13800000000',
            province='广东', city='深圳', district='南山', address='测试地址',
        )
        cls.partner = partner

        def make_po(code, created_by=None, department=None, org=None):
            return PurchaseOrder.objects.create(
                code=code, partner=partner, warehouse=warehouse, order_date=date(2026, 11, 1),
                created_by=created_by, department=department, org=org,
            )

        cls.po_root = make_po('PO-1', cls.owner, cls.dept_root, cls.hq)
        cls.po_child = make_po('PO-2', cls.owner, cls.dept_child, cls.hq)
        cls.po_other = make_po('PO-3', cls.owner, cls.dept_other, cls.org_b)
        cls.po_self = make_po('PO-4', cls.u_self, cls.dept_root, cls.hq)
        cls.po_self_childdept = make_po('PO-5', cls.u_self, cls.dept_child, cls.hq)
        cls.po_self_orgb = make_po('PO-6', cls.u_self, cls.dept_root, cls.org_b)
        cls.po_grant_a = make_po('PO-7', cls.u_orggrant, cls.dept_other, cls.org_a)
        cls.po_grant_hq = make_po('PO-8', cls.u_orggrant, cls.dept_root, cls.hq)
        cls.po_grant_b = make_po('PO-9', cls.u_orggrant, cls.dept_other, cls.org_b)
        cls.po_legacy = make_po('PO-10')
        cls.po_nodept_own = make_po('PO-11', cls.u_nodept)
        cls.po_noorg_own = make_po('PO-12', cls.u_noorg)
        cls.all_po_codes = set(
            PurchaseOrder.objects.values_list('code', flat=True)
        )

        channel = Channel.objects.create(code='scope_test', name='测试渠道')
        cls.order_hq = Order.objects.create(
            channel=channel, order_number='SO-1', total_amount=Decimal('10.00'),
            final_amount=Decimal('10.00'), payment_method='alipay', org=cls.hq,
        )
        cls.order_b = Order.objects.create(
            channel=channel, order_number='SO-2', total_amount=Decimal('20.00'),
            final_amount=Decimal('20.00'), payment_method='alipay', org=cls.org_b,
        )

        cls.payable_root = Payable.objects.create(
            code='AP-1', partner=partner, purchase_order=cls.po_root, amount=Decimal('100.00'),
        )
        cls.payable_other = Payable.objects.create(
            code='AP-2', partner=partner, purchase_order=cls.po_other, amount=Decimal('200.00'),
        )
        cls.payable_grant_hq = Payable.objects.create(
            code='AP-3', partner=partner, purchase_order=cls.po_grant_hq, amount=Decimal('300.00'),
        )

        cls.wh_hq = Warehouse.objects.create(
            org=cls.hq, name='华东仓', code='WH-HQ', contact='李四', phone='13900000000',
            province='上海', city='上海', district='浦东', address='测试地址',
        )
        cls.wh_b = Warehouse.objects.create(
            org=cls.org_b, name='华南仓', code='WH-B', contact='王五', phone='13700000000',
            province='广东', city='广州', district='天河', address='测试地址',
        )

    def setUp(self):
        cache.clear()  # 角色/组织变更信号只 bump 版本号，测试间清缓存避免串档

    def po_codes(self, user):
        return set(PurchaseOrder.objects.for_user(user).values_list('code', flat=True))


class PurchaseOrderScopeTests(DataScopeTestBase):
    """三维修剪（归属人 + 部门 + 组织）。"""

    def test_unauthenticated_sees_nothing(self):
        self.assertEqual(PurchaseOrder.objects.for_user(AnonymousUser()).count(), 0)

    def test_superuser_sees_all(self):
        self.assertEqual(self.po_codes(self.su), self.all_po_codes)

    def test_all_scope_ignores_org_and_dept(self):
        self.assertEqual(self.po_codes(self.u_all), self.all_po_codes)

    def test_self_scope_filters_owner_and_org(self):
        self.assertEqual(self.po_codes(self.u_self), {'PO-4', 'PO-5'})

    def test_department_scope_matches_own_dept_only(self):
        # 本部门不看下级部门；组织维再裁掉华南公司单据
        self.assertEqual(self.po_codes(self.u_dept), {'PO-1', 'PO-4', 'PO-8'})

    def test_department_below_includes_child_dept(self):
        self.assertEqual(
            self.po_codes(self.u_below), {'PO-1', 'PO-2', 'PO-4', 'PO-5', 'PO-8'},
        )

    def test_role_org_grant_unions_own_org(self):
        # 本人总部 + 角色授权华东 → 华南单不可见
        self.assertEqual(self.po_codes(self.u_orggrant), {'PO-7', 'PO-8'})

    def test_department_scope_without_dept_falls_back_to_self(self):
        # 无部门且角色未授权部门 → 退回本人；组织未配置 → 组织维跳过（org 为空的本人单可见）
        self.assertEqual(self.po_codes(self.u_nodept), {'PO-11'})

    def test_self_scope_without_any_org_config(self):
        self.assertEqual(self.po_codes(self.u_noorg), {'PO-12'})


class OwnerlessModelScopeTests(DataScopeTestBase):
    """无归属人维度模型（商城订单/仓库）只剩组织裁剪。"""

    def order_numbers(self, user):
        return set(Order.objects.for_user(user).values_list('order_number', flat=True))

    def test_order_self_scope_uses_own_org(self):
        self.assertEqual(self.order_numbers(self.u_self), {'SO-1'})

    def test_order_self_scope_without_org_config_is_empty(self):
        # 修复点：self 档 + 无归属人维度 + 完全未配置组织 → 不可见，而不是整表放行
        self.assertEqual(self.order_numbers(self.u_noorg), set())

    def test_order_all_scope_sees_both(self):
        self.assertEqual(self.order_numbers(self.u_all), {'SO-1', 'SO-2'})

    def test_warehouse_self_scope_filters_by_org(self):
        codes = set(Warehouse.objects.for_user(self.u_self).values_list('code', flat=True))
        self.assertEqual(codes, {'WH-TEST', 'WH-HQ'})


class RelationPathScopeTests(DataScopeTestBase):
    """跨关系维度路径：应付按 purchase_order__org / purchase_order__department。"""

    def payable_codes(self, user):
        return set(Payable.objects.for_user(user).values_list('code', flat=True))

    def test_department_scope_through_purchase_order(self):
        self.assertEqual(self.payable_codes(self.u_dept), {'AP-1', 'AP-3'})

    def test_department_below_through_purchase_order(self):
        self.assertEqual(self.payable_codes(self.u_below), {'AP-1', 'AP-3'})

    def test_self_scope_through_purchase_order_owner(self):
        self.assertEqual(self.payable_codes(self.u_orggrant), {'AP-3'})

    def test_all_scope_sees_every_payable(self):
        self.assertEqual(self.payable_codes(self.u_all), {'AP-1', 'AP-2', 'AP-3'})


class ScopeSnapshotTests(DataScopeTestBase):
    """创建时归属快照：组织回退默认组织，部门取管理员扩展位。"""

    def test_snapshot_uses_profile_org_and_dept(self):
        self.assertEqual(
            scope_kwargs(PurchaseOrder, self.u_self),
            {'org_id': self.hq.id, 'department_id': self.dept_root.id},
        )

    def test_snapshot_org_falls_back_to_default_org(self):
        self.assertEqual(
            scope_kwargs(PurchaseOrder, self.u_nodept),
            {'org_id': self.hq.id, 'department_id': None},
        )

    def test_snapshot_drops_fields_absent_on_model(self):
        # 商城订单无部门字段，只留 org_id
        self.assertEqual(scope_kwargs(Order, self.u_self), {'org_id': self.hq.id})

    def test_snapshot_without_user_uses_default_org(self):
        self.assertEqual(scope_ownership(None), {'org_id': self.hq.id, 'department_id': None})


class DepartmentSubtreeTests(DataScopeTestBase):
    def test_subtree_includes_self_and_children(self):
        self.assertEqual(
            services.department_subtree_ids(self.dept_root.id),
            [self.dept_root.id, self.dept_child.id],
        )

    def test_subtree_without_self(self):
        self.assertEqual(
            services.department_subtree_ids(self.dept_root.id, include_self=False),
            [self.dept_child.id],
        )
