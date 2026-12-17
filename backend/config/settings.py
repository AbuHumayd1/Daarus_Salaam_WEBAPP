import os
from django.core.exceptions import ImproperlyConfigured


def env_list(name, default=''):
    return [v.strip() for v in os.environ.get(name, default).split(',') if v.strip()]


SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY is required')
DEBUG = False
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1')
ROOT_URLCONF = 'config.urls'
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'rest_framework',
    'accounts',
    'academics',
    'admissions',
    'finance',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'config.cors.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
]
# API authentication uses opaque bearer tokens, not cookies, so CSRF middleware is not needed
# (see docs/adr/0001-authentication.md). No cookie-based session is ever created.
AUTH_USER_MODEL = 'accounts.User'
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.environ.get('PGDATABASE', 'daarus'), 'USER': os.environ.get('PGUSER', 'daarus'), 'PASSWORD': os.environ.get('PGPASSWORD', ''), 'HOST': os.environ.get('PGHOST', 'localhost'), 'PORT': os.environ.get('PGPORT', '5432'), 'OPTIONS': {'sslmode': os.environ.get('PGSSLMODE', 'verify-full')}}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
# Verify the server certificate against the system CA store unless a CA file is given.
# libpq rejects sslrootcert=system with any weaker sslmode, so only set it here.
if DATABASES['default']['OPTIONS']['sslmode'] == 'verify-full':
    DATABASES['default']['OPTIONS']['sslrootcert'] = os.environ.get('PGSSLROOTCERT', 'system')
USE_TZ = True
TIME_ZONE = 'UTC'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 12}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['accounts.authentication.SessionTokenAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 25,
    'DEFAULT_THROTTLE_CLASSES': ['accounts.throttling.DbRateThrottle'],
    'NUM_PROXIES': int(os.environ.get('NUM_PROXIES', '0')),
}
# Scope -> "count/seconds". Enforced by accounts.throttling.DbRateThrottle (shared across workers).
RATE_LIMITS = {
    'default': (600, 60),
    'login': (10, 60),
    'register': (5, 3600),
    'password_reset': (5, 3600),
    'token_confirm': (20, 3600),
    'enquiry': (10, 3600),
    'payment_init': (20, 3600),
    'webhook': (600, 60),
}
LOGIN_FAILURE_WINDOW_SECONDS = 900
LOGIN_FAILURE_LIMIT = 8
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024

# Session lifetimes for bearer tokens.
AUTH_SESSION_IDLE_SECONDS = int(os.environ.get('AUTH_SESSION_IDLE_SECONDS', 12 * 3600))
AUTH_SESSION_MAX_SECONDS = int(os.environ.get('AUTH_SESSION_MAX_SECONDS', 14 * 24 * 3600))
ACTIVATION_TOKEN_SECONDS = 7 * 24 * 3600
EMAIL_VERIFY_TOKEN_SECONDS = 2 * 24 * 3600
PASSWORD_RESET_TOKEN_SECONDS = 3600

# Cross-origin access for the separately hosted frontend (explicit origins only, no cookies).
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS')
FRONTEND_BASE_URL = os.environ.get('FRONTEND_BASE_URL', 'http://localhost:4173').rstrip('/')

EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'true').lower() == 'true'
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'Daarus Salaam <no-reply@localhost>')

# Payments: test mode only unless the owner explicitly enables live mode.
PAYSTACK_SECRET_KEY = os.environ.get('PAYSTACK_SECRET_KEY', '')
PAYSTACK_ALLOW_LIVE = os.environ.get('PAYSTACK_ALLOW_LIVE', 'false').lower() == 'true'
PAYSTACK_BASE_URL = os.environ.get('PAYSTACK_BASE_URL', 'https://api.paystack.co')
PAYSTACK_CALLBACK_URL = os.environ.get('PAYSTACK_CALLBACK_URL', FRONTEND_BASE_URL + '/portal/payments/return')
if PAYSTACK_SECRET_KEY.startswith('sk_live_') and not PAYSTACK_ALLOW_LIVE:
    raise ImproperlyConfigured('Live Paystack keys are refused unless PAYSTACK_ALLOW_LIVE=true is set deliberately')
DEFAULT_CURRENCY = 'NGN'

# Online applications stay closed until the owner has approved the admissions policy (docs/foundation.md).
ADMISSIONS_ENABLED = os.environ.get('ADMISSIONS_ENABLED', 'false').lower() == 'true'
