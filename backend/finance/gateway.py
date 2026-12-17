"""Thin Paystack client (no third-party dependency). Tests replace get_gateway()."""
import json
import urllib.error
import urllib.request

from django.conf import settings


class GatewayError(Exception):
    pass


class GatewayUnavailable(GatewayError):
    pass


class PaystackGateway:
    def __init__(self, secret, base_url):
        self.secret, self.base_url = secret, base_url.rstrip('/')

    def _call(self, method, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, method=method, headers={
            'Authorization': f'Bearer {self.secret}', 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = json.loads(resp.read().decode())
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise GatewayError('The payment provider could not be reached.') from exc
        if not body.get('status'):
            raise GatewayError(body.get('message', 'The payment provider rejected the request.'))
        return body['data']

    def initialize(self, email, amount_minor, reference, currency, callback_url, metadata=None):
        data = self._call('POST', '/transaction/initialize', {
            'email': email, 'amount': amount_minor, 'reference': reference, 'currency': currency,
            'callback_url': callback_url, 'metadata': metadata or {}})
        return {'authorization_url': data['authorization_url'], 'reference': data['reference']}

    def verify(self, reference):
        data = self._call('GET', f'/transaction/verify/{reference}')
        return {'status': data.get('status'), 'amount': data.get('amount'), 'currency': data.get('currency'),
                'reference': data.get('reference'), 'id': str(data.get('id', ''))}


def get_gateway():
    if not settings.PAYSTACK_SECRET_KEY:
        raise GatewayUnavailable('Online payment is not configured.')
    return PaystackGateway(settings.PAYSTACK_SECRET_KEY, settings.PAYSTACK_BASE_URL)
