from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APIClient

from accounts.models import AuthEvent, Permission, Role, User, UserRole
from accounts.rbac import sync_registry

from .base import PASSWORD, ApiTestCase

NEW_PASSWORD = 'Another-strong-pass-77'


class AdminBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.sysadmin = self.make_user('root@example.com', ['system_admin'])
        self.inst = self.make_user('inst@example.com', ['institute_admin'])
        self.admissions = self.make_user('adm@example.com', ['admissions_officer'])
        self.student = self.make_user('stu@example.com', ['student'])
        self.applicant = self.make_user('app@example.com', ['applicant'])

    def invite(self, actor, email='new.staff@example.com', roles=('instructor',)):
        return self.client_for(actor).post('/api/v1/admin/users/invite/', {'email': email, 'full_name': 'New Staff', 'roles': list(roles)}, format='json')


class PermissionEnforcementTests(AdminBase):
    def test_anonymous_is_401_and_unprivileged_users_are_403_on_every_admin_route(self):
        gets = ['/api/v1/admin/users/', f'/api/v1/admin/users/{self.student.pk}/', '/api/v1/admin/roles/',
                '/api/v1/admin/permissions/', '/api/v1/admin/audit-events/']
        for url in gets:
            self.assertEqual(APIClient().get(url).status_code, 401, url)
            for user in (self.student, self.applicant):
                self.assertEqual(self.client_for(user).get(url).status_code, 403, (url, user.email))
        posts = [('/api/v1/admin/users/invite/', {'email': 'x@example.com', 'full_name': 'x', 'roles': ['instructor']}),
                 (f'/api/v1/admin/users/{self.applicant.pk}/suspend/', {}),
                 (f'/api/v1/admin/users/{self.applicant.pk}/reactivate/', {})]
        for url, body in posts:
            for user in (self.student, self.applicant, self.admissions):
                self.assertEqual(self.client_for(user).post(url, body, format='json').status_code, 403, (url, user.email))
        self.assertEqual(self.client_for(self.student).put(f'/api/v1/admin/users/{self.applicant.pk}/roles/', {'roles': ['student']}, format='json').status_code, 403)

    def test_permissions_come_from_roles_and_audit_requires_audit_view(self):
        self.assertEqual(self.client_for(self.admissions).get('/api/v1/admin/audit-events/').status_code, 403)
        self.assertEqual(self.client_for(self.inst).get('/api/v1/admin/audit-events/').status_code, 200)
        self.assertEqual(self.client_for(self.admissions).get('/api/v1/admin/users/').status_code, 200)

    def test_removing_a_role_permission_takes_effect_immediately(self):
        role = Role.objects.get(slug='admissions_officer')
        role.permissions.remove(Permission.objects.get(codename='users.view'))
        self.assertEqual(self.client_for(self.admissions).get('/api/v1/admin/users/').status_code, 403)

    def test_user_list_search_filter_and_pagination(self):
        client = self.client_for(self.inst)
        self.assertEqual(client.get('/api/v1/admin/users/?q=stu@').json()['count'], 1)
        self.assertEqual(client.get('/api/v1/admin/users/?role=applicant').json()['count'], 1)
        page = client.get('/api/v1/admin/users/?page_size=2').json()
        self.assertEqual((page['count'], len(page['results'])), (5, 2))
        self.assertNotIn('password', str(page).lower())

    def test_ordinary_users_cannot_read_other_accounts(self):
        # /me is the only per-user endpoint available without users.view.
        self.assertEqual(self.client_for(self.student).get(f'/api/v1/admin/users/{self.applicant.pk}/').status_code, 403)
        self.assertEqual(self.client_for(self.student).get('/api/v1/auth/me/').json()['email'], 'stu@example.com')


class InvitationTests(AdminBase):
    def test_invitation_and_activation_flow(self):
        res = self.invite(self.inst)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()['status'], 'invited')
        self.assertEqual(self.login('new.staff@example.com', PASSWORD).status_code, 401)
        token = self.last_token()
        activate = lambda t, pw: APIClient().post('/api/v1/auth/activate/', {'token': t, 'password': pw}, format='json')
        self.assertEqual(activate(token, 'short').status_code, 400)
        self.assertEqual(activate(token, NEW_PASSWORD).status_code, 200)
        self.assertEqual(activate(token, NEW_PASSWORD).status_code, 400)  # single use
        res = self.login('new.staff@example.com', NEW_PASSWORD)
        self.assertEqual(res.json()['user']['dashboard'], '/portal/instructor')
        self.assertTrue(res.json()['user']['email_verified'])

    def test_resend_invalidates_previous_link(self):
        self.invite(self.inst)
        first = self.last_token()
        user = User.objects.get(email='new.staff@example.com')
        self.assertEqual(self.client_for(self.inst).post(f'/api/v1/admin/users/{user.pk}/resend-invitation/').status_code, 200)
        activate = lambda t: APIClient().post('/api/v1/auth/activate/', {'token': t, 'password': NEW_PASSWORD}, format='json').status_code
        self.assertEqual(activate(first), 400)
        self.assertEqual(activate(self.last_token()), 200)

    def test_cannot_invite_existing_email_or_unknown_role(self):
        self.assertEqual(self.invite(self.inst, email='STU@example.com').status_code, 400)
        self.assertEqual(self.invite(self.inst, roles=('wizard',)).status_code, 400)

    def test_privilege_escalation_is_blocked_and_audited(self):
        # An institute administrator may not mint a system administrator or an equal-rank peer.
        self.assertEqual(self.invite(self.inst, roles=('system_admin',)).status_code, 403)
        self.assertEqual(self.invite(self.inst, roles=('institute_admin',)).status_code, 403)
        self.assertFalse(User.objects.filter(email='new.staff@example.com').exists())
        self.assertTrue(AuthEvent.objects.filter(event_type='privilege_escalation_blocked', actor=self.inst).exists())
        # Mixed list including a forbidden role grants nothing.
        self.assertEqual(self.invite(self.inst, roles=('instructor', 'system_admin')).status_code, 403)
        self.assertFalse(User.objects.filter(email='new.staff@example.com').exists())

    def test_system_admin_may_invite_any_role(self):
        self.assertEqual(self.invite(self.sysadmin, roles=('system_admin',)).status_code, 201)

    def test_role_without_invite_permission_cannot_invite(self):
        instructor = self.make_user('ins@example.com', ['instructor'])
        self.assertEqual(self.invite(instructor).status_code, 403)

    def test_cannot_grant_a_role_whose_permissions_the_actor_lacks(self):
        # A custom lower-ranked role that holds a permission its manager does not have.
        role = Role.objects.create(slug='special', name='Special', rank=20, is_staff_role=True)
        role.permissions.add(Permission.objects.get(codename='finance.refund'))
        academic = self.make_user('acad@example.com', ['academic_admin'])
        Role.objects.get(slug='academic_admin').permissions.add(
            Permission.objects.get(codename='users.invite'), Permission.objects.get(codename='roles.assign'))
        self.assertEqual(self.invite(academic, roles=('special',)).status_code, 403)
        self.assertEqual(self.invite(academic, roles=('instructor',)).status_code, 201)


class RoleAssignmentTests(AdminBase):
    def put_roles(self, actor, target, roles):
        return self.client_for(actor).put(f'/api/v1/admin/users/{target.pk}/roles/', {'roles': roles}, format='json')

    def test_assign_role_and_force_resign_in(self):
        stale = self.client_for(self.student)
        res = self.put_roles(self.inst, self.student, ['student', 'instructor'])
        self.assertEqual(res.status_code, 200)
        self.assertEqual(sorted(res.json()['roles']), ['instructor', 'student'])
        self.assertEqual(stale.get('/api/v1/auth/me/').status_code, 401)

    def test_cannot_change_own_roles(self):
        self.assertEqual(self.put_roles(self.inst, self.inst, ['institute_admin', 'system_admin']).status_code, 403)
        self.assertEqual(self.put_roles(self.sysadmin, self.sysadmin, ['student']).status_code, 403)

    def test_cannot_escalate_via_role_assignment(self):
        self.assertEqual(self.put_roles(self.inst, self.student, ['system_admin']).status_code, 403)
        self.assertEqual(self.put_roles(self.inst, self.student, ['institute_admin']).status_code, 403)
        self.assertEqual(User.objects.get(pk=self.student.pk).role_slugs(), ['student'])

    def test_cannot_manage_equal_or_higher_rank_users(self):
        other = self.make_user('inst2@example.com', ['institute_admin'])
        self.assertEqual(self.put_roles(self.inst, other, ['student']).status_code, 403)
        self.assertEqual(self.put_roles(self.inst, self.sysadmin, ['student']).status_code, 403)

    def test_last_system_admin_is_protected(self):
        second = self.make_user('root2@example.com', ['system_admin'])
        self.assertEqual(self.put_roles(self.sysadmin, second, ['instructor']).status_code, 200)
        third = self.make_user('root3@example.com', ['system_admin'])
        client = self.client_for(self.sysadmin)
        self.assertEqual(client.post(f'/api/v1/admin/users/{third.pk}/suspend/', {}, format='json').status_code, 200)
        self.client_for(third)  # suspended: token still issuable directly but unusable
        fresh = self.make_user('root4@example.com', ['system_admin'])
        self.assertEqual(self.put_roles(fresh, self.sysadmin, ['instructor']).status_code, 200)
        # now `fresh` is the only active system admin; nobody else can demote or suspend it
        self.assertEqual(self.put_roles(self.sysadmin, fresh, ['instructor']).status_code, 403)

    def test_empty_or_unknown_role_lists_rejected(self):
        self.assertEqual(self.put_roles(self.inst, self.student, []).status_code, 400)
        self.assertEqual(self.put_roles(self.inst, self.student, ['nonexistent']).status_code, 400)

    def test_only_roles_manage_can_edit_role_permissions_and_system_admin_is_fixed(self):
        url = '/api/v1/admin/roles/instructor/'
        body = {'permissions': ['portal.instructor', 'users.view']}
        self.assertEqual(self.client_for(self.inst).patch(url, body, format='json').status_code, 403)
        self.assertEqual(self.client_for(self.sysadmin).patch(url, body, format='json').status_code, 200)
        self.assertEqual(self.client_for(self.sysadmin).patch(url, {'permissions': ['nope.nope']}, format='json').status_code, 400)
        self.assertEqual(self.client_for(self.sysadmin).patch('/api/v1/admin/roles/system_admin/', {'permissions': []}, format='json').status_code, 403)


class SuspensionTests(AdminBase):
    def test_suspend_revokes_sessions_blocks_login_and_reactivation_restores(self):
        victim = self.client_for(self.student)
        res = self.client_for(self.inst).post(f'/api/v1/admin/users/{self.student.pk}/suspend/', {'reason': 'Policy breach'}, format='json')
        self.assertEqual((res.status_code, res.json()['status']), (200, 'suspended'))
        self.assertEqual(victim.get('/api/v1/auth/me/').status_code, 401)
        self.assertEqual(self.login('stu@example.com').status_code, 401)
        self.assertEqual(self.client_for(self.inst).post(f'/api/v1/admin/users/{self.student.pk}/suspend/', {}, format='json').status_code, 400)
        res = self.client_for(self.inst).post(f'/api/v1/admin/users/{self.student.pk}/reactivate/')
        self.assertEqual(res.json()['status'], 'active')
        self.assertEqual(self.login('stu@example.com').status_code, 200)
        types = list(AuthEvent.objects.filter(user=self.student, actor=self.inst).values_list('event_type', flat=True))
        self.assertIn('user_suspended', types)
        self.assertIn('user_reactivated', types)

    def test_cannot_suspend_self_or_peers_or_superiors(self):
        for target in (self.inst, self.sysadmin):
            res = self.client_for(self.inst).post(f'/api/v1/admin/users/{target.pk}/suspend/', {}, format='json')
            self.assertEqual(res.status_code, 403, target.email)
        self.assertEqual(self.client_for(self.sysadmin).post(f'/api/v1/admin/users/{self.sysadmin.pk}/suspend/', {}, format='json').status_code, 403)

    def test_missing_user_is_404(self):
        self.assertEqual(self.client_for(self.inst).post('/api/v1/admin/users/99999/suspend/', {}, format='json').status_code, 404)


class AuditTests(AdminBase):
    def test_audit_list_filters_and_never_contains_secrets(self):
        self.login('stu@example.com')
        self.login('stu@example.com', 'wrong-password-123')
        data = self.client_for(self.inst).get('/api/v1/admin/audit-events/?event_type=login').json()
        self.assertEqual(data['count'], 2)
        flat = str(data).lower()
        self.assertNotIn(PASSWORD.lower(), flat)
        self.assertNotIn('wrong-password', flat)
        self.assertNotIn('token_hash', flat)


class SystemAdminCommandTests(ApiTestCase):
    def test_creates_first_admin_once(self):
        import os
        os.environ['DJANGO_ADMIN_PASSWORD'] = PASSWORD
        try:
            call_command('create_system_admin', email='Owner@Example.com', full_name='Owner')
            user = User.objects.get(email='owner@example.com')
            self.assertEqual(user.role_slugs(), ['system_admin'])
            self.assertEqual(self.login('owner@example.com').status_code, 200)
            with self.assertRaises(CommandError):
                call_command('create_system_admin', email='b@example.com', full_name='B')
        finally:
            del os.environ['DJANGO_ADMIN_PASSWORD']

    def test_weak_password_refused(self):
        import os
        os.environ['DJANGO_ADMIN_PASSWORD'] = 'weak'
        try:
            with self.assertRaises(CommandError):
                call_command('create_system_admin', email='b@example.com', full_name='B')
        finally:
            del os.environ['DJANGO_ADMIN_PASSWORD']
        self.assertFalse(User.objects.exists())


class RegistrySyncTests(ApiTestCase):
    def test_sync_is_idempotent_and_keeps_local_customisation_but_restores_rank(self):
        role = Role.objects.get(slug='instructor')
        role.permissions.add(Permission.objects.get(codename='users.view'))
        Role.objects.filter(pk=role.pk).update(rank=99)
        sync_registry()
        sync_registry()
        role.refresh_from_db()
        self.assertEqual(role.rank, 30)
        self.assertIn('users.view', role.permissions.values_list('codename', flat=True))
        self.assertEqual(Role.objects.get(slug='system_admin').permissions.count(), Permission.objects.count())

    def test_no_public_role_is_staff(self):
        from accounts.registry import SELF_REGISTRATION_ROLE
        self.assertFalse(Role.objects.get(slug=SELF_REGISTRATION_ROLE).is_staff_role)
