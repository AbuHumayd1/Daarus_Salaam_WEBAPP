from rest_framework import serializers

from .models import AuthEvent, AuthSession, Permission, Role, User


def user_payload(user, include_permissions=True):
    top = user.top_role()
    data = {
        'id': user.pk,
        'email': user.email,
        'full_name': user.full_name,
        'phone': user.phone,
        'preferred_language': user.preferred_language,
        'email_verified': user.email_verified_at is not None,
        'roles': sorted(user.role_slugs()),
        'dashboard': (top.dashboard_route if top and top.dashboard_route else '/'),
        'created_at': user.created_at,
    }
    if include_permissions:
        data['permissions'] = sorted(user.permission_codes())
    return data


def admin_user_payload(user):
    data = user_payload(user, include_permissions=False)
    data.update({
        'status': 'suspended' if user.suspended_at else ('active' if user.activated_at else 'invited'),
        'suspended_at': user.suspended_at, 'suspended_reason': user.suspended_reason,
        'last_login': user.last_login,
    })
    return data


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class TokenPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)


class ProfileSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    preferred_language = serializers.CharField(max_length=8, required=False, allow_blank=True)


class InviteSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    roles = serializers.ListField(child=serializers.SlugField(), allow_empty=False, max_length=8)


class RolesSerializer(serializers.Serializer):
    roles = serializers.ListField(child=serializers.SlugField(), allow_empty=False, max_length=8)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default='')


class RolePermissionsSerializer(serializers.Serializer):
    permissions = serializers.ListField(child=serializers.CharField(max_length=64), max_length=100)


def role_payload(role):
    return {'slug': role.slug, 'name': role.name, 'rank': role.rank, 'is_staff_role': role.is_staff_role,
            'is_system': role.is_system, 'permissions': sorted(p.codename for p in role.permissions.all())}


def session_payload(session, current_id=None):
    return {'id': str(session.id), 'created_at': session.created_at, 'last_seen_at': session.last_seen_at,
            'user_agent': session.user_agent, 'ip_address': session.ip_address, 'current': session.id == current_id}


def event_payload(event):
    return {'id': event.pk, 'event_type': event.event_type, 'success': event.success,
            'user': event.user_id, 'actor': event.actor_id, 'email': event.email_attempted,
            'ip_address': event.ip_address, 'detail': event.detail, 'created_at': event.created_at}
