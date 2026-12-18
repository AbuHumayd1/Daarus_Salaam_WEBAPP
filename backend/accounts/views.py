from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import AuthEvent, AuthSession, Permission, Role, User
from .permissions import HasPerm
from .serializers import (EmailSerializer, InviteSerializer, LoginSerializer, PasswordChangeSerializer, ProfileSerializer,
                          ReasonSerializer, RegisterSerializer, RolePermissionsSerializer, RolesSerializer,
                          TokenPasswordSerializer, TokenSerializer, admin_user_payload, event_payload, role_payload,
                          session_payload, user_payload)
from .throttling import hit


class PublicView(APIView):
    """Unauthenticated endpoint: ignores any Authorization header instead of failing on it."""
    authentication_classes = []
    permission_classes = [AllowAny]


ACCEPTED = {'detail': 'If the details are valid, you will receive an email shortly.'}


class RegisterView(PublicView):
    throttle_scope = 'register'

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.register_applicant(request, **s.validated_data)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class LoginView(PublicView):
    throttle_scope = 'login'

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            user, session, raw = services.login(request, **s.validated_data)
        except services.BadLogin:
            return Response({'detail': services.GENERIC_LOGIN_ERROR}, status=status.HTTP_401_UNAUTHORIZED)
        except services.TooManyAttempts:
            return Response({'detail': 'Too many failed attempts. Try again later or reset your password.'},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)
        return Response({'token': raw, 'expires_at': session.expires_at, 'user': user_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        session = request.auth
        AuthSession.objects.filter(pk=session.pk).update(revoked_at=timezone.now())
        services.audit('logout', request, user=request.user, email=request.user.email)
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutAllView(APIView):
    def post(self, request):
        services.revoke_sessions(request.user)
        services.audit('logout_all', request, user=request.user, email=request.user.email)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(user_payload(request.user))

    def patch(self, request):
        s = ProfileSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        for field, value in s.validated_data.items():
            setattr(user, field, value.strip())
        user.save(update_fields=list(s.validated_data))
        services.audit('profile_updated', request, user=user, email=user.email, fields=sorted(s.validated_data))
        return Response(user_payload(user))


class ActivateView(PublicView):
    throttle_scope = 'token_confirm'

    def post(self, request):
        s = TokenPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.activate_account(request, **s.validated_data)
        return Response({'detail': 'Your account is active. You can now sign in.'})


class VerifyEmailConfirmView(PublicView):
    throttle_scope = 'token_confirm'

    def post(self, request):
        s = TokenSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.verify_email(request, s.validated_data['token'])
        return Response({'detail': 'Email verified. You can now sign in.'})


class VerifyEmailRequestView(PublicView):
    """Resend verification. Public (an unverified account cannot sign in) and non-enumerating."""
    throttle_scope = 'password_reset'

    def post(self, request):
        s = EmailSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email = services.normalise_email(s.validated_data['email'])
        if hit('verify_email', 'email:' + email):
            user = User.objects.filter(email__iexact=email, email_verified_at__isnull=True, suspended_at__isnull=True,
                                       invited_by__isnull=True).first()
            if user and user.has_usable_password():
                services.request_email_verification(request, user)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class PasswordResetRequestView(PublicView):
    throttle_scope = 'password_reset'

    def post(self, request):
        s = EmailSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email = services.normalise_email(s.validated_data['email'])
        if hit('password_reset_email', 'email:' + email):
            services.request_password_reset(request, email)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmView(PublicView):
    throttle_scope = 'token_confirm'

    def post(self, request):
        s = TokenPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.reset_password(request, **s.validated_data)
        return Response({'detail': 'Password updated. Please sign in.'})


class PasswordChangeView(APIView):
    def post(self, request):
        s = PasswordChangeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.change_password(request, request.user, s.validated_data['current_password'],
                                 s.validated_data['new_password'], session=request.auth)
        return Response({'detail': 'Password changed. Other devices have been signed out.'})


class SessionListView(APIView):
    def get(self, request):
        rows = AuthSession.objects.filter(user=request.user, revoked_at__isnull=True, expires_at__gt=timezone.now())
        return Response([session_payload(s, request.auth.id) for s in rows.order_by('-last_seen_at')])


class SessionRevokeView(APIView):
    def delete(self, request, session_id):
        # Scoped to the caller: another user's session id behaves exactly like a missing one.
        session = get_object_or_404(AuthSession, pk=session_id, user=request.user, revoked_at__isnull=True)
        session.revoked_at = timezone.now()
        session.save(update_fields=['revoked_at'])
        services.audit('session_revoked', request, user=request.user, email=request.user.email)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---- Administration --------------------------------------------------------------------------

class AdminPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100


class UserListView(APIView):
    permission_classes = [HasPerm('users.view')]

    def get(self, request):
        qs = User.objects.prefetch_related('roles').order_by('-created_at')
        q = request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(full_name__icontains=q))
        role = request.query_params.get('role')
        if role:
            qs = qs.filter(roles__slug=role)
        st = request.query_params.get('status')
        if st == 'suspended':
            qs = qs.filter(suspended_at__isnull=False)
        elif st == 'invited':
            qs = qs.filter(activated_at__isnull=True)
        elif st == 'active':
            qs = qs.filter(activated_at__isnull=False, suspended_at__isnull=True)
        paginator = AdminPagination()
        page = paginator.paginate_queryset(qs.distinct(), request)
        return paginator.get_paginated_response([admin_user_payload(u) for u in page])


class UserDetailView(APIView):
    permission_classes = [HasPerm('users.view')]

    def get(self, request, pk):
        return Response(admin_user_payload(get_object_or_404(User, pk=pk)))

    def patch(self, request, pk):
        if not request.user.has_perm_code('users.update'):
            raise PermissionDenied()
        target = get_object_or_404(User, pk=pk)
        services._assert_can_manage(request.user, target)
        s = ProfileSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        for field, value in s.validated_data.items():
            setattr(target, field, value.strip())
        target.save(update_fields=list(s.validated_data))
        services.audit('profile_updated', request, user=target, actor=request.user, email=target.email, fields=sorted(s.validated_data))
        return Response(admin_user_payload(target))


class InviteView(APIView):
    permission_classes = [HasPerm('users.invite')]

    def post(self, request):
        s = InviteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        user = services.invite_user(request, request.user, d['email'], d['full_name'], d['roles'])
        return Response(admin_user_payload(user), status=status.HTTP_201_CREATED)


class ResendInvitationView(APIView):
    permission_classes = [HasPerm('users.invite')]

    def post(self, request, pk):
        services.resend_invitation(request, request.user, get_object_or_404(User, pk=pk))
        return Response({'detail': 'Invitation sent.'})


class SuspendView(APIView):
    permission_classes = [HasPerm('users.suspend')]

    def post(self, request, pk):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = services.suspend_user(request, request.user, get_object_or_404(User, pk=pk), s.validated_data['reason'])
        return Response(admin_user_payload(user))


class ReactivateView(APIView):
    permission_classes = [HasPerm('users.suspend')]

    def post(self, request, pk):
        user = services.reactivate_user(request, request.user, get_object_or_404(User, pk=pk))
        return Response(admin_user_payload(user))


class UserRolesView(APIView):
    permission_classes = [HasPerm('roles.assign')]

    def put(self, request, pk):
        s = RolesSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        target = get_object_or_404(User, pk=pk)
        services.set_roles(request, request.user, target, s.validated_data['roles'])
        target = User.objects.get(pk=target.pk)
        return Response(admin_user_payload(target))


class RoleListView(APIView):
    permission_classes = [HasPerm('roles.view')]

    def get(self, request):
        return Response([role_payload(r) for r in Role.objects.prefetch_related('permissions')])


class RoleDetailView(APIView):
    permission_classes = [HasPerm('roles.manage')]

    @transaction.atomic
    def patch(self, request, slug):
        role = get_object_or_404(Role, slug=slug)
        s = RolePermissionsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if role.slug == 'system_admin':
            raise PermissionDenied('The System Administrator role always holds every permission.')
        if role.rank >= request.user.top_rank():
            raise PermissionDenied('You cannot edit a role of equal or higher rank.')
        codes = set(s.validated_data['permissions'])
        perms = list(Permission.objects.filter(codename__in=codes))
        if len(perms) != len(codes):
            raise ValidationError({'permissions': 'Unknown permission code.'})
        before = sorted(p.codename for p in role.permissions.all())
        role.permissions.set(perms)
        for user in User.objects.filter(roles=role):
            services.revoke_sessions(user)
        services.audit('role_permissions_changed', request, actor=request.user, role=role.slug, before=before, after=sorted(codes))
        return Response(role_payload(Role.objects.prefetch_related('permissions').get(pk=role.pk)))


class PermissionListView(APIView):
    permission_classes = [HasPerm('roles.view')]

    def get(self, request):
        return Response([{'codename': p.codename, 'description': p.description} for p in Permission.objects.order_by('codename')])


class AuditEventListView(APIView):
    permission_classes = [HasPerm('audit.view')]

    def get(self, request):
        qs = AuthEvent.objects.all()
        for field, lookup in (('event_type', 'event_type'), ('user', 'user_id')):
            value = request.query_params.get(field)
            if value:
                qs = qs.filter(**{lookup: value})
        paginator = AdminPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response([event_payload(e) for e in page])
