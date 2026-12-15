import os
import subprocess
import sys
from django.test import SimpleTestCase

class ProductionSettingsTests(SimpleTestCase):
    def run_python(self, code, **overrides):
        env = dict(os.environ, DJANGO_SECRET_KEY='test-' + 'x'*60,
                   DJANGO_ALLOWED_HOSTS='example.invalid', PGSSLMODE='verify-full')
        env.pop('PGSSLROOTCERT', None)
        env.update(overrides)
        return subprocess.run([sys.executable, '-c', code], env=env, capture_output=True)

    def run_settings(self, **overrides):
        return self.run_python(
            'from config import production as p; assert p.SECURE_SSL_REDIRECT and p.CSRF_COOKIE_SECURE and p.SESSION_COOKIE_SECURE and p.X_FRAME_OPTIONS == "DENY"',
            **overrides)
    def test_secure_defaults(self):
        result = self.run_settings()
        self.assertEqual(result.returncode, 0, result.stderr.decode())
    def test_no_redirect_loop_behind_proxy(self):
        code = (
            'import django; django.setup(); from django.test import Client; c = Client(); '
            'h = {"HTTP_HOST": "example.invalid"}; '
            'assert c.get("/api/health/", HTTP_X_FORWARDED_PROTO="https", **h).status_code == 200; '
            'assert c.get("/api/health/", **h).status_code == 301'
        )
        result = self.run_python(code, DJANGO_SETTINGS_MODULE='config.production')
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_database_certificate_is_verified(self):
        result = self.run_python(
            'from config import production as p; '
            'assert p.DATABASES["default"]["OPTIONS"]["sslrootcert"] == "system"')
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_wsgi_defaults_to_production(self):
        result = self.run_python(
            'import os; os.environ.pop("DJANGO_SETTINGS_MODULE", None); '
            'from config.wsgi import application; '
            'assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.production"')
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_reject_weak_secret(self):
        self.assertNotEqual(self.run_settings(DJANGO_SECRET_KEY='weak').returncode, 0)
    def test_reject_wildcard(self):
        self.assertNotEqual(self.run_settings(DJANGO_ALLOWED_HOSTS='*').returncode, 0)
    def test_reject_unverified_tls(self):
        self.assertNotEqual(self.run_settings(PGSSLMODE='require').returncode, 0)

    def test_custom_database_ca(self):
        result = self.run_python(
            'from config import production as p; assert p.DATABASES["default"]["OPTIONS"]["sslrootcert"] == "/tmp/provider-ca.pem"',
            PGSSLROOTCERT='/tmp/provider-ca.pem')
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_reject_other_unverified_modes(self):
        for mode in ('disable', 'allow', 'prefer', 'verify-ca'):
            with self.subTest(mode=mode):
                self.assertNotEqual(self.run_settings(PGSSLMODE=mode).returncode, 0)
