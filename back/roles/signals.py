"""RBAC 变更信号 → 版本号 bump（D14 即时生效）。"""
from django.db.models.signals import post_delete, post_save

from .models import Department, Menu, Org, Role, RoleDept, RoleMenu, RoleOrg, UserRole
from . import services


def _on_rbac_change(sender, **kwargs):
    services.invalidate_permissions()


for _model in (Role, Menu, RoleMenu, UserRole, RoleDept, RoleOrg, Org, Department):
    post_save.connect(
        _on_rbac_change, sender=_model,
        dispatch_uid=f'rbac_bump_save_{_model._meta.label_lower}',
    )
    post_delete.connect(
        _on_rbac_change, sender=_model,
        dispatch_uid=f'rbac_bump_delete_{_model._meta.label_lower}',
    )
