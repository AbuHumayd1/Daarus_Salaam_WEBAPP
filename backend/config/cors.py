from django.conf import settings
from django.http import HttpResponse


class CorsMiddleware:
    """Minimal explicit-origin CORS for the separately hosted SPA.

    Credentials (cookies) are never allowed; authentication uses the Authorization header.
    """

    allow_headers = 'Authorization, Content-Type'
    allow_methods = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get('Origin')
        allowed = bool(origin) and origin in settings.CORS_ALLOWED_ORIGINS
        if allowed and request.method == 'OPTIONS' and 'Access-Control-Request-Method' in request.headers:
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if origin:
            response['Vary'] = ', '.join(filter(None, [response.get('Vary'), 'Origin']))
        if allowed:
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Headers'] = self.allow_headers
            response['Access-Control-Allow-Methods'] = self.allow_methods
            response['Access-Control-Max-Age'] = '600'
        return response
