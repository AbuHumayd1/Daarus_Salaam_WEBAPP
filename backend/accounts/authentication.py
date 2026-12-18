from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import AuthSession, hash_token

TOUCH_INTERVAL = timedelta(seconds=60)


class SessionTokenAuthentication(BaseAuthentication):
    keyword = b'bearer'

    def authenticate_header(self, request):
        return 'Bearer'

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != self.keyword:
            return None
        if len(parts) != 2:
            raise AuthenticationFailed('Invalid authorization header.')
        try:
            raw = parts[1].decode()
        except UnicodeError:
            raise AuthenticationFailed('Invalid token.')
        session = AuthSession.objects.select_related('user').filter(token_hash=hash_token(raw)).first()
        now = timezone.now()
        if (session is None or session.revoked_at or session.expires_at <= now
                or session.last_seen_at + timedelta(seconds=settings.AUTH_SESSION_IDLE_SECONDS) <= now):
            raise AuthenticationFailed('Invalid or expired session.')
        user = session.user
        if not user.is_active:
            raise AuthenticationFailed('Invalid or expired session.')
        if now - session.last_seen_at >= TOUCH_INTERVAL:
            AuthSession.objects.filter(pk=session.pk).update(last_seen_at=now)
        request.auth_session = session
        return user, session
