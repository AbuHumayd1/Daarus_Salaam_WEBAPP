import hashlib
from datetime import timedelta
import secrets
import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


def hash_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


class Permission(models.Model):
    codename = models.CharField(max_length=64, unique=True)
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.codename


class Role(models.Model):
    slug = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    rank = models.PositiveSmallIntegerField(default=0, help_text='Higher outranks lower; limits who may manage whom.')
    is_staff_role = models.BooleanField(default=False, help_text='Privileged: never self-assignable or publicly registrable.')
    is_system = models.BooleanField(default=False)
    dashboard_route = models.CharField(max_length=80, blank=True)
    permissions = models.ManyToManyField(Permission, related_name='roles', blank=True)

    class Meta:
        ordering = ['-rank', 'slug']

    def __str__(self):
        return self.slug


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, full_name='', password=None, **extra):
        if not email:
            raise ValueError('Email is required')
        user = self.model(email=self.normalize_email(email).lower(), full_name=full_name, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    email = models.EmailField(max_length=254, unique=True)  # always stored lowercase (see save)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32, blank=True)
    preferred_language = models.CharField(max_length=8, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspended_reason = models.CharField(max_length=300, blank=True)
    suspended_by = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    invited_by = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    roles = models.ManyToManyField(Role, through='UserRole', through_fields=('user', 'role'), related_name='users')

    objects = UserManager()
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        ordering = ['id']

    def save(self, *args, **kwargs):
        self.email = (self.email or '').strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.activated_at is not None and self.suspended_at is None

    @property
    def is_suspended(self):
        return self.suspended_at is not None

    def __str__(self):
        return self.email

    def role_slugs(self):
        if not hasattr(self, '_role_cache'):
            self._role_cache = list(self.roles.values_list('slug', flat=True))
        return self._role_cache

    def permission_codes(self):
        if not hasattr(self, '_perm_cache'):
            self._perm_cache = set(
                Permission.objects.filter(roles__users=self).values_list('codename', flat=True))
        return self._perm_cache

    def has_perm_code(self, codename):
        return self.is_active and codename in self.permission_codes()

    def top_role(self):
        return self.roles.order_by('-rank').first()

    def top_rank(self):
        role = self.top_role()
        return role.rank if role else 0

    def clear_caches(self):
        for attr in ('_role_cache', '_perm_cache'):
            self.__dict__.pop(attr, None)


class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name='user_roles')
    granted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'role'], name='accounts_userrole_unique')]


class AuthSession(models.Model):
    """Server-side session behind an opaque bearer token. Only the token hash is stored."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='auth_sessions')
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'revoked_at'])]

    @classmethod
    def issue(cls, user, request=None, now=None):
        from django.conf import settings
        now = now or timezone.now()
        raw = secrets.token_urlsafe(32)
        meta = getattr(request, 'META', {}) if request is not None else {}
        session = cls.objects.create(
            user=user, token_hash=hash_token(raw), last_seen_at=now,
            expires_at=now + timedelta(seconds=settings.AUTH_SESSION_MAX_SECONDS),
            user_agent=meta.get('HTTP_USER_AGENT', '')[:200], ip_address=client_ip(request))
        return session, raw


class OneTimeToken(models.Model):
    ACTIVATION, EMAIL_VERIFY, PASSWORD_RESET = 'activation', 'email_verify', 'password_reset'
    PURPOSES = [(ACTIVATION, 'Account activation'), (EMAIL_VERIFY, 'Email verification'), (PASSWORD_RESET, 'Password reset')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='one_time_tokens')
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'purpose'])]

    @classmethod
    def issue(cls, user, purpose, lifetime_seconds):
        """Create a token, invalidating earlier unused ones for the same purpose. Returns the raw token once."""
        now = timezone.now()
        cls.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=now)
        raw = secrets.token_urlsafe(32)
        cls.objects.create(user=user, purpose=purpose, token_hash=hash_token(raw),
                           expires_at=now + timedelta(seconds=lifetime_seconds))
        return raw


class AuthEvent(models.Model):
    """Append-only authentication and account-administration audit trail."""
    event_type = models.CharField(max_length=40, db_index=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='auth_events')
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    email_attempted = models.CharField(max_length=254, blank=True)
    success = models.BooleanField(default=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError('Audit events are append-only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('Audit events are append-only')


class ThrottleHit(models.Model):
    scope = models.CharField(max_length=40)
    key = models.CharField(max_length=128)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=['scope', 'key', 'created_at'])]


def client_ip(request):
    if request is None:
        return None
    from django.conf import settings
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    proxies = settings.REST_FRAMEWORK.get('NUM_PROXIES', 0)
    if proxies and forwarded:
        parts = [p.strip() for p in forwarded.split(',') if p.strip()]
        if len(parts) >= proxies:
            return parts[-proxies]
    return request.META.get('REMOTE_ADDR') or None
