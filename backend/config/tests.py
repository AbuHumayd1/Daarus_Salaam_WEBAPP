from django.test import SimpleTestCase
class HealthTests(SimpleTestCase):
    def test_health(self):
        self.assertEqual(self.client.get('/api/health/').json(), {'status': 'ok'})
    def test_post_rejected(self):
        self.assertEqual(self.client.post('/api/health/').status_code, 405)
