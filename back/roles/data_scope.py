"""
统一数据范围（D14 单一执行点；M0 加组织维度，组织+部门双维）。

业务模型声明三个维度字段路径（不含后缀 `_id`，支持跨关系路径）：
    class OrderQuerySet(DataScopeQuerySet):
        scope_user_field = 'created_by'      # 记录归属人；None = 该模型无归属人维度
        scope_dept_field = 'department'      # 记录部门；None = 该模型无部门维度
        scope_org_field = 'org'              # 记录组织；None = 该模型无组织维度

    class Order(models.Model):
        objects = DataScopeManager()

视图统一调用 Model.objects.for_user(request.user)，禁止各模块自行实现过滤。

过滤口径：
- 超管 / data_scope=all → 不裁剪
- 组织维度：命中「角色授权组织 ∪ 本人组织」；两者都没配置时跳过该维度（存量账号兼容）
- self → 归属人=本人；模型无归属人维度时只剩组织裁剪（无组织配置则不可见）
- department / department_below → 命中「角色授权部门 ∪ 本人部门（及下级）」；
  模型无部门维度时只剩组织裁剪；本人无部门且角色未授权部门时退回 self 口径
- 单据归属字段为空（历史数据未回填）的行，只有 all 档可见
"""
from django.db import models

from .models import DataScope
from . import services


class DataScopeQuerySet(models.QuerySet):
    scope_user_field = 'created_by'
    scope_dept_field = None
    scope_org_field = None

    def for_user(self, user):
        """按用户数据范围过滤：组织维 + self / department / department_below / all。"""
        if user is None or not getattr(user, 'is_authenticated', False):
            return self.none()
        if user.is_superuser:
            return self
        scope = services.user_data_scope(user)
        if scope == DataScope.ALL:
            return self

        queryset = self
        org_configured = False
        if self.scope_org_field:
            org_ids = services.user_org_ids(user)
            if org_ids is not None:
                org_configured = True
                if not org_ids:
                    return queryset.none()
                queryset = queryset.filter(**{f'{self.scope_org_field}_id__in': org_ids})

        if scope == DataScope.SELF:
            if not self.scope_user_field:
                # 无归属人维度（如商城订单）：只能靠组织裁剪；完全未配置组织时不可见
                return queryset if org_configured else queryset.none()
            return queryset.filter(**{self.scope_user_field: user})

        if not self.scope_dept_field:
            return queryset
        dept_ids = services.user_scope_dept_ids(user, scope)
        if not dept_ids:
            # 无部门可依（未配置部门且角色未授权部门）→ 退回本人口径，避免整表不可见
            if not self.scope_user_field:
                return queryset.none()
            return queryset.filter(**{self.scope_user_field: user})
        return queryset.filter(**{f'{self.scope_dept_field}_id__in': dept_ids})


class DataScopeManager(models.Manager.from_queryset(DataScopeQuerySet)):
    """对外统一管理器：Model.objects.for_user(user)。"""


def scoped_manager(user_field='created_by', dept_field=None, org_field=None):
    """按模型维度声明生成管理器：objects = scoped_manager('operator', 'department', 'org')。"""
    queryset_class = type('ScopedQuerySet', (DataScopeQuerySet,), {
        'scope_user_field': user_field,
        'scope_dept_field': dept_field,
        'scope_org_field': org_field,
    })
    return DataScopeManager.from_queryset(queryset_class)()


def scope_ownership(user=None):
    """单据创建时的归属快照：org_id 取操作人组织（回退默认组织），department_id 取操作人部门。

    返回值直接展开进 Model.objects.create(...)；模型无对应字段时由 scope_kwargs 过滤。
    """
    profile = getattr(user, 'admin_profile', None) if user is not None else None
    return {
        'org_id': services.user_org_id(user),
        'department_id': getattr(profile, 'department_id', None),
    }


def scope_kwargs(model, user=None):
    """按模型实际字段裁剪 scope_ownership 结果，供 create(**scope_kwargs(...)) 使用。"""
    attnames = {field.attname for field in model._meta.concrete_fields}
    return {k: v for k, v in scope_ownership(user).items() if k in attnames}
