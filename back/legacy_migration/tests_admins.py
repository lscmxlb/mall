import os
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from roles.models import Role, UserRole

from .models import LegacyIdMap
from .admin_services import LEGACY_ADMIN_ENTITY, import_legacy_admins

User = get_user_model()

BCRYPT_DIGEST = '$2y$10$yGrx4Ld5x8hWiQt0RV1eP.2cMDyE6sssgy8VJM0xB.XWOtCYLmodC'

ADMIN_COLUMNS = [
    'id', 'account', 'pwd', 'real_name', 'roles', 'level', 'status', 'add_time',
]


def _dump(admin_rows, role_rows=(('2', '事业部管理员'),)):
    def ddl(table, columns):
        body = ',\n'.join(f'  `{column}` text' for column in columns)
        return f'CREATE TABLE `{table}` (\n{body}\n) ENGINE=InnoDB;\n'

    def insert(table, rows):
        values = ',\n'.join(
            '(' + ','.join('NULL' if v is None else f"'{v}'" for v in row) + ')'
            for row in rows
        )
        return f'INSERT INTO `{table}` VALUES {values};\n'

    parts = [
        ddl('eb_system_admin', ADMIN_COLUMNS),
        insert('eb_system_admin', admin_rows),
        ddl('eb_system_role', ['id', 'role_name']),
        insert('eb_system_role', role_rows),
    ]
    return ''.join(parts)


class LegacyAdminImportTests(TestCase):
    def setUp(self):
        self.role, _ = Role.objects.get_or_create(
            role_code='tenant_admin', defaults={'name': '租户管理员'},
        )
        self.admin = User.objects.create(username='admin', is_staff=True, is_superuser=True)
        self.admin.set_password('admin123')
        self.admin.save()
        self.customer = User.objects.create(username='19817076790')
        fd, self.dump_path = tempfile.mkstemp(suffix='.sql')
        os.close(fd)
        self.addCleanup(os.unlink, self.dump_path)
        with open(self.dump_path, 'w', encoding='utf-8') as fh:
            fh.write(_dump([
                ('1', 'admin', BCRYPT_DIGEST, 'CRMEB', '', '0', '1', '2020-01-01 00:00:00'),
                ('4', '19817076790', BCRYPT_DIGEST, '张涛', '5', '1', '1', '2020-01-02 00:00:00'),
                ('5', 'liu', BCRYPT_DIGEST, 'liu', '2', '1', '1', '2020-01-03 00:00:00'),
                ('8', '15538214307', BCRYPT_DIGEST, '杨振华', '8', '1', '0', '2020-01-04 00:00:00'),
            ]))

    def test_reuses_existing_staff_and_suffixes_customer_collision(self):
        result = import_legacy_admins(self.dump_path)
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['stats']['reused'], 1)

        self.admin.refresh_from_db()
        self.assertEqual(self.admin.username, 'admin')
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.admin.check_password('admin123'))

        customer = User.objects.get(username='19817076790')
        self.assertFalse(customer.is_staff)
        imported = User.objects.get(username='19817076790_admin')
        self.assertTrue(imported.is_staff)
        self.assertFalse(imported.is_superuser)
        self.assertTrue(imported.password.startswith('bcrypt_legacy$'))
        self.assertTrue(imported.check_password('admin123'))
        self.assertTrue(UserRole.objects.filter(user=imported, role=self.role).exists())

        liu = User.objects.get(username='liu')
        self.assertTrue(liu.is_staff)
        self.assertEqual(liu.first_name, 'liu')
        self.assertEqual(
            timezone.localtime(liu.date_joined).date().isoformat(), '2020-01-03',
        )

        disabled = User.objects.get(username='15538214307')
        self.assertFalse(disabled.is_active)
        self.assertFalse(disabled.is_superuser)

        self.assertEqual(
            LegacyIdMap.objects.filter(entity=LEGACY_ADMIN_ENTITY).count(), 4,
        )

    def test_idempotent(self):
        import_legacy_admins(self.dump_path)
        result = import_legacy_admins(self.dump_path)
        self.assertEqual(result['stats']['created'], 0)
        self.assertEqual(result['stats']['updated'], 4)
        self.assertEqual(User.objects.count(), 5)
        self.assertEqual(
            LegacyIdMap.objects.filter(entity=LEGACY_ADMIN_ENTITY).count(), 4,
        )

    def test_dry_run_rolls_back(self):
        result = import_legacy_admins(self.dump_path, dry_run=True)
        self.assertTrue(result['dry_run'])
        self.assertFalse(User.objects.filter(username='liu').exists())
        self.assertFalse(
            LegacyIdMap.objects.filter(entity=LEGACY_ADMIN_ENTITY).exists(),
        )
