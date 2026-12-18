from datetime import timedelta

from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import AuthEvent, AuthSession, OneTimeToken, Role, User, UserRole, client_ip, hash_token
from .rbac import can_grant_role
from .registry import SELF_REGISTRATION_ROLE

_DUMMY_HASH = make_password('dummy-password-for-timing-equalisation')
GENERIC_LOGIN_ERROR = 'Incorrect email or password.'


def audit(event_type, request=None, user=None, actor=None, email='', success=True, **detail):
    meta = getattr(request, 'META', {}) if request is not None else {}
    return AuthEvent.objects.create(
        event_type=event_type, user=user, actor=actor, email_attempted=email[:254], success=success,
        ip_address=client_ip(request), user_agent=meta.get('HTTP_USER_AGENT', '')[:200], detail=detail)


def normalise_email(email):
    return (email or '').strip().lower()


def validate_new_password(password, user=None):
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise ValidationError({'password': list(exc.messages)})


def _link(path, token):
    return f'{settings.FRONTEND_BASE_URL}{path}?token={token}'


def _mail(user, subject, body):
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)


def send_activation_email(user, token, invited_by=None):
    who = f' by {invited_by.full_name}' if invited_by else ''
    _mail(user, 'Activate your Daarus Salaam account',
          f'Assalamu alaykum {user.full_name},\n\nAn account was created for you{who}. '
          f'Set your password to activate it (the link works once and expires in 7 days):\n\n{_link("/activate", token)}\n')


def send_verification_email(user, token):
    _mail(user, 'Verify your email address',
          f'Assalamu alaykum {user.full_name},\n\nConfirm your email address to finish creating your Daarus Salaam account:\n\n'
          f'{_link("/verify-email", token)}\n\nIf you did not request this, you can ignore this message.')


def send_reset_email(user, token):
    _mail(user, 'Reset your Daarus Salaam password',
          f'A password reset was requested for your account. The link works once and expires in one hour:\n\n'
          f'{_link("/reset-password", token)}\n\nIf you did not request this, you can ignore this message.')


# ---- Public registration (applicants only) ---------------------------------------------------

def register_applicant(request, email, full_name, password):
    """Create an applicant account. Always behaves the same to the caller whether or not the email exists."""
    email = normalise_email(email)
    validate_new_password(password)
    existing = User.objects.filter(email__iexact=email).first()
    if existing is not None:
        audit('register_duplicate', request, user=existing, email=email, success=False)
        _mail(existing, 'Your Daarus Salaam account',
              'Someone tried to register this email address, but an account already exists. '
              'If this was you, sign in or use "Forgot password". Otherwise you can ignore this message.')
        return None
    try:
        with transaction.atomic():
            user = User.objects.create_user(email=email, full_name=full_name.strip(), password=password)
            UserRole.objects.create(user=user, role=Role.objects.get(slug=SELF_REGISTRATION_ROLE))
    except IntegrityError:  # concurrent duplicate
        return None
    token = OneTimeToken.issue(user, OneTimeToken.EMAIL_VERIFY, settings.EMAIL_VERIFY_TOKEN_SECONDS)
    send_verification_email(user, token)
    audit('register', request, user=user, email=email)
    return user


# ---- Tokens ------------------------------------------------------------------------------------

def _consume(raw, purposes):
    """Atomically consume a one-time token; returns the user or raises a generic validation error."""
    row = (OneTimeToken.objects.select_for_update().select_related('user')
           .filter(token_hash=hash_token(raw or ''), purpose__in=purposes).first())
    now = timezone.now()
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise ValidationError({'token': 'This link is invalid or has expired.'})
    row.used_at = now
    row.save(update_fields=['used_at'])
    return row


@transaction.atomic
def verify_email(request, raw):
    row = _consume(raw, [OneTimeToken.EMAIL_VERIFY])
    user = row.user
    now = timezone.now()
    user.email_verified_at = user.email_verified_at or now
    user.activated_at = user.activated_at or now  # self-registered accounts activate on verification
    user.save(update_fields=['email_verified_at', 'activated_at'])
    audit('email_verified', request, user=user, email=user.email)
    return user


@transaction.atomic
def activate_account(request, token, password):
    row = _consume(token, [OneTimeToken.ACTIVATION])
    user = row.user
    if user.suspended_at:
        raise ValidationError({'token': 'This link is invalid or has expired.'})
    validate_new_password(password, user)
    now = timezone.now()
    user.set_password(password)
    user.activated_at = user.activated_at or now
    user.email_verified_at = user.email_verified_at or now
    user.save(update_fields=['password', 'activated_at', 'email_verified_at'])
    audit('account_activated', request, user=user, email=user.email)
    return user


def request_email_verification(request, user):
    if user.email_verified_at:
        return
    token = OneTimeToken.issue(user, OneTimeToken.EMAIL_VERIFY, settings.EMAIL_VERIFY_TOKEN_SECONDS)
    send_verification_email(user, token)
    audit('email_verification_sent', request, user=user, email=user.email)


def request_password_reset(request, email):
    email = normalise_email(email)
    user = User.objects.filter(email__iexact=email).first()
    if user is not None and user.is_active and user.has_usable_password():
        token = OneTimeToken.issue(user, OneTimeToken.PASSWORD_RESET, settings.PASSWORD_RESET_TOKEN_SECONDS)
        send_reset_email(user, token)
        audit('password_reset_requested', request, user=user, email=email)
    else:
        audit('password_reset_requested', request, email=email, success=False, reason='no_active_account')


@transaction.atomic
def reset_password(request, token, password):
    row = _consume(token, [OneTimeToken.PASSWORD_RESET])
    user = row.user
    if not user.is_active:
        raise ValidationError({'token': 'This link is invalid or has expired.'})
    validate_new_password(password, user)
    user.set_password(password)
    user.save(update_fields=['password'])
    revoke_sessions(user)
    audit('password_reset', request, user=user, email=user.email)
    return user


# ---- Sessions ----------------------------------------------------------------------------------

def login_failures(email, now=None):
    now = now or timezone.now()
    since = now - timedelta(seconds=settings.LOGIN_FAILURE_WINDOW_SECONDS)
    return AuthEvent.objects.filter(event_type='login', success=False, email_attempted=email, created_at__gt=since).count()


def login(request, email, password):
    email = normalise_email(email)
    if login_failures(email) >= settings.LOGIN_FAILURE_LIMIT:
        audit('login', request, email=email, success=False, reason='too_many_failures')
        raise _TooManyAttempts()
    user = User.objects.filter(email__iexact=email).first()
    # Always run a password hash so response time does not reveal whether the account exists.
    ok = check_password(password, user.password if user and user.has_usable_password() else _DUMMY_HASH)
    reason = None
    if user is None or not ok:
        reason = 'bad_credentials'
    elif not user.activated_at:
        reason = 'not_activated'
    elif user.suspended_at:
        reason = 'suspended'
    if reason:
        audit('login', request, user=user, email=email, success=False, reason=reason)
        raise _BadLogin()
    session, raw = AuthSession.issue(user, request)
    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])
    audit('login', request, user=user, email=email)
    return user, session, raw


class _BadLogin(Exception):
    pass


class _TooManyAttempts(Exception):
    pass


BadLogin, TooManyAttempts = _BadLogin, _TooManyAttempts


def revoke_sessions(user, except_session=None):
    qs = AuthSession.objects.filter(user=user, revoked_at__isnull=True)
    if except_session is not None:
        qs = qs.exclude(pk=except_session.pk)
    return qs.update(revoked_at=timezone.now())


def change_password(request, user, current, new, session=None):
    if not user.check_password(current):
        audit('password_change', request, user=user, email=user.email, success=False, reason='bad_current')
        raise ValidationError({'current_password': 'Current password is incorrect.'})
    validate_new_password(new, user)
    user.set_password(new)
    user.save(update_fields=['password'])
    revoke_sessions(user, except_session=session)
    audit('password_change', request, user=user, email=user.email)


# ---- Administration ----------------------------------------------------------------------------

def _require(actor, code):
    if not actor.has_perm_code(code):
        raise PermissionDenied()


def _assert_can_manage(actor, target):
    """Actors may only manage users who rank strictly below them (system administrators: any other user)."""
    if actor.pk == target.pk:
        raise PermissionDenied('You cannot perform this action on your own account.')
    if 'system_admin' in actor.role_slugs():
        return
    if target.top_rank() >= actor.top_rank():
        raise PermissionDenied('You cannot manage a user of equal or higher rank.')


def invite_user(request, actor, email, full_name, role_slugs):
    _require(actor, 'users.invite')
    email = normalise_email(email)
    roles = list(Role.objects.filter(slug__in=role_slugs))
    if not roles or len(roles) != len(set(role_slugs)):
        raise ValidationError({'roles': 'One or more roles are unknown.'})
    for role in roles:
        if not can_grant_role(actor, role):
            audit('privilege_escalation_blocked', request, actor=actor, email=email, success=False, role=role.slug)
            raise PermissionDenied(f'You are not allowed to grant the {role.name} role.')
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError({'email': 'An account with this email already exists.'})
    with transaction.atomic():
        user = User.objects.create_user(email=email, full_name=full_name.strip(), invited_by=actor)
        UserRole.objects.bulk_create([UserRole(user=user, role=r, granted_by=actor) for r in roles])
        token = OneTimeToken.issue(user, OneTimeToken.ACTIVATION, settings.ACTIVATION_TOKEN_SECONDS)
    send_activation_email(user, token, invited_by=actor)
    audit('user_invited', request, user=user, actor=actor, email=email, roles=[r.slug for r in roles])
    return user


def resend_invitation(request, actor, target):
    _require(actor, 'users.invite')
    _assert_can_manage(actor, target)
    if target.activated_at:
        raise ValidationError({'detail': 'This account is already activated.'})
    token = OneTimeToken.issue(target, OneTimeToken.ACTIVATION, settings.ACTIVATION_TOKEN_SECONDS)
    send_activation_email(target, token, invited_by=actor)
    audit('invitation_resent', request, user=target, actor=actor, email=target.email)


def set_roles(request, actor, target, role_slugs):
    _require(actor, 'roles.assign')
    _assert_can_manage(actor, target)
    wanted = set(role_slugs)
    roles = {r.slug: r for r in Role.objects.filter(slug__in=wanted)}
    if set(roles) != wanted or not wanted:
        raise ValidationError({'roles': 'One or more roles are unknown, or no role was given.'})
    current = {r.slug: r for r in target.roles.all()}
    for slug in wanted - set(current):
        if not can_grant_role(actor, roles[slug]):
            audit('privilege_escalation_blocked', request, actor=actor, user=target, success=False, role=slug)
            raise PermissionDenied(f'You are not allowed to grant the {roles[slug].name} role.')
    for slug in set(current) - wanted:
        if not can_grant_role(actor, current[slug]):
            raise PermissionDenied(f'You are not allowed to remove the {current[slug].name} role.')
    if 'system_admin' in current and 'system_admin' not in wanted:
        _ensure_other_system_admin(target)
    with transaction.atomic():
        UserRole.objects.filter(user=target, role__slug__in=set(current) - wanted).delete()
        UserRole.objects.bulk_create([UserRole(user=target, role=roles[s], granted_by=actor) for s in wanted - set(current)])
        revoke_sessions(target)  # permissions changed: force a fresh sign-in
    target.clear_caches()
    audit('roles_changed', request, user=target, actor=actor, email=target.email, before=sorted(current), after=sorted(wanted))


def _ensure_other_system_admin(target):
    others = (User.objects.filter(roles__slug='system_admin', activated_at__isnull=False, suspended_at__isnull=True)
              .exclude(pk=target.pk).distinct().count())
    if others == 0:
        raise ValidationError({'detail': 'The last active system administrator cannot be removed or suspended.'})


@transaction.atomic
def suspend_user(request, actor, target, reason=''):
    _require(actor, 'users.suspend')
    _assert_can_manage(actor, target)
    target = User.objects.select_for_update().get(pk=target.pk)
    if target.suspended_at:
        raise ValidationError({'detail': 'This account is already suspended.'})
    if 'system_admin' in target.role_slugs():
        _ensure_other_system_admin(target)
    target.suspended_at = timezone.now()
    target.suspended_reason = reason[:300]
    target.suspended_by = actor
    target.save(update_fields=['suspended_at', 'suspended_reason', 'suspended_by'])
    revoke_sessions(target)
    audit('user_suspended', request, user=target, actor=actor, email=target.email, reason=reason[:300])
    return target


@transaction.atomic
def reactivate_user(request, actor, target):
    _require(actor, 'users.suspend')
    _assert_can_manage(actor, target)
    if not target.suspended_at:
        raise ValidationError({'detail': 'This account is not suspended.'})
    target.suspended_at = None
    target.suspended_reason = ''
    target.suspended_by = None
    target.save(update_fields=['suspended_at', 'suspended_reason', 'suspended_by'])
    audit('user_reactivated', request, user=target, actor=actor, email=target.email)
    return target
