import os
import subprocess
import sys
from django.test import SimpleTestCase

class ProductionSettingsTests(SimpleTestCase):
    def run_settings(self, **overrides):
        env = dict(os.environ, DJANGO_SECRET_KEY='test-' + 'x'*60,
                   DJANGO_ALLOWED_HOSTS='example.invalid', PGSSLMODE='verify-full')
        env.update(overrides)
        return subprocess.run([sys.executable, '-c',
            'from config import production as p; assert p.SECURE_SSL_REDIRECT and p.CSRF_COOKIE_SECURE and p.SESSION_COOKIE_SECURE and p.X_FRAME_OPTIONS == "DENY"'],
            env=env, capture_output=True)
    def test_secure_defaults(self):
        result = self.run_settings()
        self.assertEqual(result.returncode, 0, result.stderr.decode())
    def test_reject_weak_secret(self):
        self.assertNotEqual(self.run_settings(DJANGO_SECRET_KEY='weak').returncode, 0)
    def test_reject_wildcard(self):
        self.assertNotEqual(self.run_settings(DJANGO_ALLOWED_HOSTS='*').returncode, 0)
    def test_reject_unverified_tls(self):
        self.assertNotEqual(self.run_settings(PGSSLMODE='require').returncode, 0)
