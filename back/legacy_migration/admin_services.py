"""旧 crmeb 后台管理员导入。"""

from datetime import datetime

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from legacy_migration.models import LegacyIdMap
from legacy_migration.services import _as_dt, _as_int
from legacy_migration.sql_dump import load_dump
from roles.models import Role, UserRole

User = get_user_model()

ADMIN_TABLES = ('eb_system_admin', 'eb_system_role')
LEGACY_ADMIN_ENTITY = 'legacy.admin'
ADMIN_ROLE_CODE = 'tenant_admin'


def _trunc(value, limit, default=''):
    text = '' if value is None else str(value).strip()
    return (text or default)[:limit]


def _legacy_password(raw):
    text = str(raw or '').strip()
    if not text:
        return ''
    if text.startswith('bcrypt_legacy$'):
        return text
    return f'bcrypt_legacy${text}'


def _timestamp(value):
    try:
        stamp = int(value)
    except (TypeError, ValueError):
        return _as_dt(value)
    if stamp <= 0:
        return None
    return datetime.fromtimestamp(stamp, tz=timezone.get_current_timezone())


def _pick_username(account):
    base = _trunc(account, 140, 'legacy-admin')
    if not User.objects.filter(username=base).exists():
        return base
    candidate = f'{base}_admin'[:150]
    suffix = 2
    while User.objects.filter(username=candidate).exists():
        candidate = f'{base}_admin{suffix}'[:150]
        suffix += 1
    return candidate


def import_legacy_admins(dump_path, *, dry_run=False):
    """导入 eb_system_admin；旧密码保留为 bcrypt_legacy，首次登录后自动升级。"""
    data, _ = load_dump(dump_path, ADMIN_TABLES)
    role_names = {
        _as_int(row.get('id')): _trunc(row.get('role_name'), 64)
        for row in data.get('eb_system_role', [])
    }
    tenant_admin = Role.objects.filter(role_code=ADMIN_ROLE_CODE).first()
    if tenant_admin is None:
        raise ValueError(f'缺少 {ADMIN_ROLE_CODE} 角色，请先初始化角色数据')

    stats = {'created': 0, 'updated': 0, 'reused': 0, 'skipped': 0}
    accounts = []
    collisions = []
    reused_accounts = []
    errors = []

    with transaction.atomic():
        for row in data.get('eb_system_admin', []):
            legacy_id = _as_int(row.get('id'))
            account = _trunc(row.get('account'), 150)
            if not account:
                errors.append({'legacy_id': legacy_id, 'reason': '账号为空'})
                continue

            mapping = LegacyIdMap.objects.filter(
                entity=LEGACY_ADMIN_ENTITY, legacy_id=str(legacy_id),
            ).first()
            user = User.objects.filter(pk=mapping.target_id).first() if mapping else None
            created = user is None
            reused = False

            if created:
                existing = User.objects.filter(username=account).first()
                if existing is not None and existing.is_staff:
                    user = existing
                    username = user.username
                    created = False
                    reused = True
                    reused_accounts.append({'account': account, 'user_id': user.pk})
                else:
                    username = _pick_username(account)
                    if username != account:
                        collisions.append({'account': account, 'username': username})
                    user = User(username=username)
            else:
                username = user.username

            role_ids = [
                _as_int(item) for item in str(row.get('roles') or '').split(',')
                if _as_int(item) > 0
            ]
            role_label = '、'.join(role_names.get(rid, str(rid)) for rid in role_ids)
            is_superuser = _as_int(row.get('level')) == 0

            user.first_name = _trunc(row.get('real_name'), 150, account)
            user.last_name = ''
            user.is_staff = True
            user.is_superuser = is_superuser
            user.is_active = _as_int(row.get('status')) == 1
            if created:
                user.email = ''
                joined = _timestamp(row.get('add_time'))
                if joined:
                    user.date_joined = joined
            password = _legacy_password(row.get('pwd'))
            if password and (created or not user.has_usable_password()):
                user.password = password
            elif created:
                user.set_unusable_password()
            user.save()

            if not is_superuser:
                UserRole.objects.get_or_create(user=user, role=tenant_admin)

            note = f'旧角色: {role_label}' if role_label else ''
            if username != account:
                note = f'{note} 旧账号: {account}'.strip()
            if reused:
                note = f'{note} 复用已有后台账号'.strip()
            LegacyIdMap.objects.update_or_create(
                entity=LEGACY_ADMIN_ENTITY, legacy_id=str(legacy_id),
                defaults={'target_id': user.pk, 'note': note[:255]},
            )
            stats['reused' if reused else ('created' if created else 'updated')] += 1
            accounts.append({
                'legacy_id': legacy_id,
                'account': account,
                'username': username,
                'real_name': user.first_name,
                'active': user.is_active,
                'superuser': user.is_superuser,
                'reused': reused,
                'legacy_roles': role_label,
            })

        if dry_run:
            transaction.set_rollback(True)

    return {
        'dry_run': dry_run,
        'stats': stats,
        'accounts': accounts,
        'collisions': collisions,
        'reused_accounts': reused_accounts,
        'errors': errors,
    }
