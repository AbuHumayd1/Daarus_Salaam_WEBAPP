import re

from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from accounts.models import AuthSession, Role, User, UserRole
from accounts.rbac import sync_registry

PASSWORD = 'Correct-horse-battery-9'
HIGH_LIMITS = {'default': (10000, 60), 'login': (10000, 60), 'register': (10000, 3600), 'password_reset': (10000, 3600),
               'token_confirm': (10000, 3600), 'enquiry': (10000, 3600), 'payment_init': (10000, 3600),
               'webhook': (10000, 60)}


class ApiTestCase(APITestCase):
    """Base for API tests: seeded roles, relaxed rate limits, and helpers for users and tokens."""
    password = PASSWORD

    def setUp(self):
        super().setUp()
        sync_registry()
        self.enterContext(override_settings(RATE_LIMITS=HIGH_LIMITS))

    def make_user(self, email, roles=(), password=PASSWORD, active=True, name='Test User'):
        from django.utils import timezone
        now = timezone.now() if active else None
        user = User.objects.create_user(email=email, full_name=name, password=password,
                                        activated_at=now, email_verified_at=now)
        for slug in roles:
            UserRole.objects.create(user=user, role=Role.objects.get(slug=slug))
        return user

    def client_for(self, user):
        """An API client authenticated with a freshly issued session token."""
        session, raw = AuthSession.issue(user)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {raw}')
        client.session_obj = session
        return client

    def login(self, email, password=PASSWORD, client=None):
        return (client or APIClient()).post('/api/v1/auth/login/', {'email': email, 'password': password}, format='json')

    @staticmethod
    def last_token():
        body = mail.outbox[-1].body
        return re.search(r'token=([\w-]+)', body).group(1)
