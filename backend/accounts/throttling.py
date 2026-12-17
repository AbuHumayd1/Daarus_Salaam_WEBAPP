from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.throttling import BaseThrottle

from .models import ThrottleHit, client_ip


def hit(scope, key, now=None):
    """Record a hit and return True if it is within the limit for scope."""
    limit, window = settings.RATE_LIMITS.get(scope, settings.RATE_LIMITS['default'])
    now = now or timezone.now()
    since = now - timedelta(seconds=window)
    with transaction.atomic():
        count = ThrottleHit.objects.filter(scope=scope, key=key, created_at__gt=since).count()
        if count >= limit:
            return False
        ThrottleHit.objects.create(scope=scope, key=key, created_at=now)
    if now.second == 0:  # opportunistic cleanup of old rows
        ThrottleHit.objects.filter(created_at__lt=now - timedelta(days=1)).delete()
    return True


class DbRateThrottle(BaseThrottle):
    """Per-IP (or per-user) rate limit stored in PostgreSQL so it holds across workers.

    A view selects its limit with `throttle_scope = '<name>'` (see settings.RATE_LIMITS).
    """

    def allow_request(self, request, view):
        scope = getattr(view, 'throttle_scope', 'default')
        user = getattr(request, 'user', None)
        ident = f'u{user.pk}' if user is not None and getattr(user, 'pk', None) else f'ip:{client_ip(request) or "unknown"}'
        self._wait = None
        return hit(scope, ident)

    def wait(self):
        return None
