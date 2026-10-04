"""
统一数据范围混入（D14 单一执行点）。

业务模型声明：
    class OrderQuerySet(DataScopeQuerySet):
        scope_user_field = 'user'          # 记录归属用户字段，默认 created_by
        scope_dept_field = 'department'    # 可选：记录直连部门字段；不设则回退"归属人所在部门"

    class Order(models.Model):
        objects = DataScopeManager()
视图统一调用 Model.objects.for_user(request.user)，禁止各模块自行实现过滤。
"""
from django.db import models

from .models import DataScope
from . import services


class DataScopeQuerySet(models.QuerySet):
    scope_user_field = 'created_by'
    scope_dept_field = None

    def for_user(self, user):
        """按用户数据范围过滤：self / department / department_below / all。"""
        if user is None or not getattr(user, 'is_authenticated', False):
            return self.none()
        if user.is_superuser:
            return self
        scope = services.user_data_scope(user)
        if scope == DataScope.ALL:
            return self
        if scope == DataScope.SELF:
            return self.filter(**{self.scope_user_field: user})
        department_id = services.user_department_id(user)
        if department_id is None:
            return self.filter(**{self.scope_user_field: user})
        if scope == DataScope.DEPARTMENT_BELOW:
            department_ids = services.department_subtree_ids(department_id, include_self=True)
        else:  # DataScope.DEPARTMENT：仅本部门
            department_ids = [department_id]
        if self.scope_dept_field:
            return self.filter(**{f'{self.scope_dept_field}_id__in': department_ids})
        return self.filter(**{f'{self.scope_user_field}__admin_profile__department_id__in': department_ids})


class DataScopeManager(models.Manager.from_queryset(DataScopeQuerySet)):
    """对外统一管理器：Model.objects.for_user(user)。"""
