import os
from django.core.exceptions import ImproperlyConfigured
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY is required')
DEBUG = False
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]
ROOT_URLCONF = 'config.urls'
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'rest_framework']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware']
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.environ.get('PGDATABASE', 'daarus'), 'USER': os.environ.get('PGUSER', 'daarus'), 'PASSWORD': os.environ.get('PGPASSWORD', ''), 'HOST': os.environ.get('PGHOST', 'localhost'), 'PORT': os.environ.get('PGPORT', '5432'), 'OPTIONS': {'sslmode': os.environ.get('PGSSLMODE', 'verify-full')}}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
# Verify the server certificate against the system CA store unless a CA file is given.
# libpq rejects sslrootcert=system with any weaker sslmode, so only set it here.
if DATABASES['default']['OPTIONS']['sslmode'] == 'verify-full':
    DATABASES['default']['OPTIONS']['sslrootcert'] = os.environ.get('PGSSLROOTCERT', 'system')
USE_TZ = True
REST_FRAMEWORK = {'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated']}
