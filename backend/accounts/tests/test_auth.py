from datetime import timedelta

from django.core import mail
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuthEvent, AuthSession, OneTimeToken, Role, ThrottleHit, User
from accounts.throttling import hit

from .base import HIGH_LIMITS, PASSWORD, ApiTestCase

NEW_PASSWORD = 'Another-strong-pass-77'


class RegistrationTests(ApiTestCase):
    def register(self, email='new@example.com', password=PASSWORD, **extra):
        return APIClient().post('/api/v1/auth/register/', {'email': email, 'full_name': 'New Person', 'password': password, **extra}, format='json')

    def test_creates_applicant_who_cannot_log_in_until_verified(self):
        self.assertEqual(self.register().status_code, 202)
        user = User.objects.get(email='new@example.com')
        self.assertEqual(user.role_slugs(), ['applicant'])
        self.assertEqual(self.login('new@example.com').status_code, 401)
        token = self.last_token()
        self.assertEqual(APIClient().post('/api/v1/auth/verify-email/', {'token': token}, format='json').status_code, 200)
        res = self.login('new@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['user']['dashboard'], '/apply')

    def test_privileged_role_cannot_be_requested_publicly(self):
        self.register(roles=['system_admin'], role='system_admin', is_staff=True)
        self.assertEqual(User.objects.get(email='new@example.com').role_slugs(), ['applicant'])
        self.assertFalse(User.objects.filter(roles__is_staff_role=True).exists())

    def test_duplicate_registration_is_indistinguishable_and_does_not_reset_password(self):
        self.make_user('taken@example.com', ['student'])
        res = self.register('Taken@Example.com', password='Different-pass-123')
        self.assertEqual(res.status_code, 202)
        self.assertEqual(User.objects.filter(email__iexact='taken@example.com').count(), 1)
        self.assertEqual(self.login('taken@example.com').status_code, 200)
        self.assertNotIn('token=', mail.outbox[-1].body)

    def test_weak_password_rejected(self):
        for pw in ('short1', 'password1234', '1234567890123'):
            self.assertEqual(self.register(password=pw).status_code, 400, pw)
        self.assertFalse(User.objects.exists())


class LoginTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('stu@example.com', ['student'])

    def test_success_returns_opaque_token_and_user_without_secrets(self):
        res = self.login('STU@example.com')
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body['user']['dashboard'], '/portal/student')
        self.assertIn('portal.student', body['user']['permissions'])
        self.assertNotIn('password', str(body).lower().replace('permissions', ''))
        self.assertNotEqual(AuthSession.objects.get().token_hash, body['token'])  # only a hash is stored

    def test_failures_are_generic(self):
        wrong = self.login('stu@example.com', 'wrong-password-123')
        unknown = self.login('nobody@example.com', 'wrong-password-123')
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_suspended_and_inactive_accounts_cannot_log_in(self):
        self.user.suspended_at = timezone.now()
        self.user.save()
        self.assertEqual(self.login('stu@example.com').status_code, 401)
        self.make_user('inv@example.com', ['student'], active=False)
        self.assertEqual(self.login('inv@example.com').status_code, 401)

    def test_unusable_password_cannot_log_in(self):
        user = User.objects.create_user(email='noPw@example.com', full_name='x', activated_at=timezone.now())
        self.assertEqual(self.login('nopw@example.com', '').status_code, 400)
        self.assertEqual(self.login(user.email, 'anything-123456').status_code, 401)

    def test_login_failures_audited_with_reason(self):
        self.login('stu@example.com', 'wrong-password-123')
        event = AuthEvent.objects.filter(event_type='login', success=False).get()
        self.assertEqual(event.detail['reason'], 'bad_credentials')
        self.assertNotIn('wrong-password', str(event.detail) + event.email_attempted)

    def test_repeated_failures_for_one_account_are_blocked_even_with_correct_password(self):
        for _ in range(8):
            self.login('stu@example.com', 'wrong-password-123')
        self.assertEqual(self.login('stu@example.com').status_code, 429)

    def test_per_ip_rate_limit(self):
        limits = dict(HIGH_LIMITS, login=(3, 60))
        with override_settings(RATE_LIMITS=limits):
            codes = [self.login('stu@example.com', 'wrong-password-123').status_code for _ in range(5)]
        self.assertEqual(codes, [401, 401, 401, 429, 429])

    def test_authenticated_requests_and_logout(self):
        res = self.login('stu@example.com')
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + res.json()['token'])
        self.assertEqual(client.get('/api/v1/auth/me/').json()['email'], 'stu@example.com')
        self.assertEqual(client.post('/api/v1/auth/logout/').status_code, 204)
        self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401)

    def test_missing_malformed_and_unknown_tokens_rejected(self):
        self.assertEqual(APIClient().get('/api/v1/auth/me/').status_code, 401)
        for header in ('Bearer', 'Bearer a b', 'Bearer nope', 'Basic abc', 'Token xyz'):
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401, header)

    def test_idle_and_absolute_expiry(self):
        client = self.client_for(self.user)
        AuthSession.objects.update(last_seen_at=timezone.now() - timedelta(hours=13))
        self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401)
        client = self.client_for(self.user)
        AuthSession.objects.filter(pk=client.session_obj.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401)

    def test_suspension_takes_effect_on_existing_tokens(self):
        client = self.client_for(self.user)
        self.user.suspended_at = timezone.now()
        self.user.save()
        self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401)

    def test_sessions_list_and_revoke_are_scoped_to_owner(self):
        other = self.make_user('other@example.com', ['student'])
        mine, theirs = self.client_for(self.user), self.client_for(other)
        listed = mine.get('/api/v1/auth/sessions/').json()
        self.assertEqual(len(listed), 1)
        self.assertEqual(mine.delete(f'/api/v1/auth/sessions/{theirs.session_obj.id}/').status_code, 404)
        self.assertEqual(theirs.get('/api/v1/auth/me/').status_code, 200)
        second = self.client_for(self.user)
        self.assertEqual(mine.delete(f'/api/v1/auth/sessions/{second.session_obj.id}/').status_code, 204)
        self.assertEqual(second.get('/api/v1/auth/me/').status_code, 401)

    def test_logout_all(self):
        a, b = self.client_for(self.user), self.client_for(self.user)
        a.post('/api/v1/auth/logout-all/')
        self.assertEqual(b.get('/api/v1/auth/me/').status_code, 401)

    def test_profile_update_only_allowed_fields(self):
        client = self.client_for(self.user)
        res = client.patch('/api/v1/auth/me/', {'full_name': 'New Name', 'phone': '0800', 'email': 'x@evil.com', 'roles': ['system_admin']}, format='json')
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual((self.user.full_name, self.user.email, self.user.role_slugs()), ('New Name', 'stu@example.com', ['student']))


class PasswordTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user('stu@example.com', ['student'])

    def request_reset(self, email):
        return APIClient().post('/api/v1/auth/password/reset/', {'email': email}, format='json')

    def test_reset_request_does_not_reveal_accounts(self):
        known, unknown = self.request_reset('stu@example.com'), self.request_reset('ghost@example.com')
        self.assertEqual((known.status_code, known.json()), (unknown.status_code, unknown.json()))
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_flow_is_single_use_and_revokes_sessions(self):
        client = self.client_for(self.user)
        self.request_reset('stu@example.com')
        token = self.last_token()
        confirm = lambda pw: APIClient().post('/api/v1/auth/password/reset/confirm/', {'token': token, 'password': pw}, format='json')
        self.assertEqual(confirm('weak').status_code, 400)
        self.assertEqual(confirm(NEW_PASSWORD).status_code, 200)
        self.assertEqual(confirm('Yet-another-pass-55').status_code, 400)
        self.assertEqual(client.get('/api/v1/auth/me/').status_code, 401)
        self.assertEqual(self.login('stu@example.com', PASSWORD).status_code, 401)
        self.assertEqual(self.login('stu@example.com', NEW_PASSWORD).status_code, 200)

    def test_expired_and_superseded_tokens_rejected(self):
        self.request_reset('stu@example.com')
        first = self.last_token()
        self.request_reset('stu@example.com')
        confirm = lambda t: APIClient().post('/api/v1/auth/password/reset/confirm/', {'token': t, 'password': NEW_PASSWORD}, format='json').status_code
        self.assertEqual(confirm(first), 400)
        OneTimeToken.objects.filter(used_at__isnull=True).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(confirm(self.last_token()), 400)

    def test_suspended_user_gets_no_reset_email(self):
        self.user.suspended_at = timezone.now()
        self.user.save()
        self.request_reset('stu@example.com')
        self.assertEqual(len(mail.outbox), 0)

    def test_token_for_one_purpose_cannot_be_used_for_another(self):
        self.request_reset('stu@example.com')
        token = self.last_token()
        res = APIClient().post('/api/v1/auth/activate/', {'token': token, 'password': NEW_PASSWORD}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_change_password(self):
        a, b = self.client_for(self.user), self.client_for(self.user)
        body = {'current_password': 'wrong-password-123', 'new_password': NEW_PASSWORD}
        self.assertEqual(a.post('/api/v1/auth/password/change/', body, format='json').status_code, 400)
        body['current_password'] = PASSWORD
        self.assertEqual(a.post('/api/v1/auth/password/change/', body, format='json').status_code, 200)
        self.assertEqual(a.get('/api/v1/auth/me/').status_code, 200)   # current session survives
        self.assertEqual(b.get('/api/v1/auth/me/').status_code, 401)   # others are signed out
        self.assertEqual(self.login('stu@example.com', NEW_PASSWORD).status_code, 200)

    def test_passwords_are_hashed(self):
        self.assertTrue(User.objects.get(pk=self.user.pk).password.startswith('pbkdf2_sha256$'))


class ThrottleTests(ApiTestCase):
    def test_window_and_isolation(self):
        with override_settings(RATE_LIMITS={'default': (2, 60), 's': (2, 60)}):
            now = timezone.now()
            self.assertTrue(hit('s', 'a', now))
            self.assertTrue(hit('s', 'a', now))
            self.assertFalse(hit('s', 'a', now))
            self.assertTrue(hit('s', 'b', now))
            self.assertTrue(hit('s', 'a', now + timedelta(seconds=61)))
        self.assertEqual(ThrottleHit.objects.filter(key='a').count(), 3)


class ConstraintTests(ApiTestCase):
    def test_email_unique_case_insensitively(self):
        self.make_user('dup@example.com')
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email='DUP@example.com', full_name='x')

    def test_user_role_unique(self):
        user = self.make_user('r@example.com', ['student'])
        from accounts.models import UserRole
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserRole.objects.create(user=user, role=Role.objects.get(slug='student'))

    def test_audit_events_are_append_only(self):
        event = AuthEvent.objects.create(event_type='x')
        event.event_type = 'y'
        with self.assertRaises(RuntimeError):
            event.save()
        with self.assertRaises(RuntimeError):
            event.delete()


class CorsTests(ApiTestCase):
    def test_only_configured_origins_allowed_and_no_credentials(self):
        with override_settings(CORS_ALLOWED_ORIGINS=['https://app.example']):
            ok = APIClient().options('/api/v1/auth/login/', HTTP_ORIGIN='https://app.example', HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST')
            bad = APIClient().options('/api/v1/auth/login/', HTTP_ORIGIN='https://evil.example', HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST')
            simple = APIClient().get('/api/health/', HTTP_ORIGIN='https://app.example')
        self.assertEqual(ok['Access-Control-Allow-Origin'], 'https://app.example')
        self.assertNotIn('Access-Control-Allow-Credentials', ok)
        self.assertNotIn('Access-Control-Allow-Origin', bad)
        self.assertEqual(simple['Access-Control-Allow-Origin'], 'https://app.example')
