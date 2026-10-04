"""创建平台超管账号（写入控制库，绑定 platform_admin 角色）。"""
import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from roles.models import Role, UserRole
from tenants.services import control_plane_db


class Command(BaseCommand):
    help = '创建平台超管账号（控制库；缺省随机密码并打印）'

    def add_arguments(self, parser):
        parser.add_argument('username', nargs='?', default='platform_admin')
        parser.add_argument('--password', default=None, help='缺省随机生成')
        parser.add_argument('--email', default='')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password'] or secrets.token_urlsafe(9)
        with control_plane_db():
            role = Role.objects.filter(role_code='platform_admin').first()
            if role is None:
                raise CommandError('platform_admin 角色不存在，请先执行 migrate --database=control')
            User = get_user_model()
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            if options['email']:
                user.email = options['email']
            user.save()
            UserRole.objects.get_or_create(user=user, role=role)
        if created:
            self.stdout.write(self.style.SUCCESS(
                f'平台超管已创建：{username} / {password}（请妥善保存）'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                f'用户已存在：{username}（密码未改动，已确保超管标记与平台角色绑定）'
            ))
