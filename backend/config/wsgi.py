import os

from django.core.wsgi import get_wsgi_application

# The server entry point is for deployment, so it fails closed to production.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.production')
application = get_wsgi_application()
