from .settings import *
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured('Production secret must be at least 50 characters')
if not os.environ.get('DJANGO_ALLOWED_HOSTS') or '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured('Explicit production hosts required')
if DATABASES['default']['OPTIONS']['sslmode'] != 'verify-full':
    raise ImproperlyConfigured('Verified database TLS required')
# TLS terminates at Render's proxy, which sets X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
MIDDLEWARE = [*MIDDLEWARE, 'django.middleware.clickjacking.XFrameOptionsMiddleware']
