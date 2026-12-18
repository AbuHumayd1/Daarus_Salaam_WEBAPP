import getpass
import os

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User, UserRole
from accounts.rbac import sync_registry


class Command(BaseCommand):
    help = ('Create the first System Administrator from the server shell. There is deliberately no web route '
            'for this. The password is read from DJANGO_ADMIN_PASSWORD or prompted; it is never a command argument.')

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True)
        parser.add_argument('--full-name', required=True)

    @transaction.atomic
    def handle(self, *args, **opts):
        sync_registry()
        if UserRole.objects.filter(role__slug='system_admin').exists():
            raise CommandError('A system administrator already exists; use the admin API to manage staff.')
        password = os.environ.get('DJANGO_ADMIN_PASSWORD') or getpass.getpass('Password: ')
        try:
            password_validation.validate_password(password)
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages))
        now = timezone.now()
        user = User.objects.create_user(email=opts['email'], full_name=opts['full_name'], password=password,
                                        activated_at=now, email_verified_at=now)
        UserRole.objects.create(user=user, role=Role.objects.get(slug='system_admin'))
        self.stdout.write(self.style.SUCCESS(f'Created system administrator {user.email}'))
