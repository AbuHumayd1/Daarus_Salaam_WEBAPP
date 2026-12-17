from rest_framework.permissions import BasePermission


def HasPerm(codename):
    """DRF permission class requiring a permission code held through one of the user's roles."""
    class _HasPerm(BasePermission):
        message = 'You do not have permission to perform this action.'

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.has_perm_code(codename))

    _HasPerm.__name__ = f'HasPerm_{codename.replace(".", "_")}'
    return _HasPerm


def HasAnyPerm(*codenames):
    class _HasAny(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and any(user.has_perm_code(c) for c in codenames))

    return _HasAny
