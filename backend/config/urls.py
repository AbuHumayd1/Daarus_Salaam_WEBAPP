from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_GET

from academics.urls import public_patterns as academics_public, staff_patterns as academics_staff
from accounts.urls import admin_patterns, auth_patterns


@require_GET
def health(request):
    """Liveness only; it does not check the database."""
    return JsonResponse({'status': 'ok'})


api_v1 = [
    path('auth/', include(auth_patterns)),
    path('admin/', include(admin_patterns)),
    path('academics/', include(academics_staff)),
    path('public/', include(academics_public)),
]

urlpatterns = [
    path('api/health/', health),
    path('api/v1/', include(api_v1)),
]
