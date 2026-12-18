from django.urls import path

from . import views as v

auth_patterns = [
    path('register/', v.RegisterView.as_view()),
    path('login/', v.LoginView.as_view()),
    path('logout/', v.LogoutView.as_view()),
    path('logout-all/', v.LogoutAllView.as_view()),
    path('me/', v.MeView.as_view()),
    path('activate/', v.ActivateView.as_view()),
    path('verify-email/', v.VerifyEmailConfirmView.as_view()),
    path('verify-email/request/', v.VerifyEmailRequestView.as_view()),
    path('password/reset/', v.PasswordResetRequestView.as_view()),
    path('password/reset/confirm/', v.PasswordResetConfirmView.as_view()),
    path('password/change/', v.PasswordChangeView.as_view()),
    path('sessions/', v.SessionListView.as_view()),
    path('sessions/<uuid:session_id>/', v.SessionRevokeView.as_view()),
]

admin_patterns = [
    path('users/', v.UserListView.as_view()),
    path('users/invite/', v.InviteView.as_view()),
    path('users/<int:pk>/', v.UserDetailView.as_view()),
    path('users/<int:pk>/suspend/', v.SuspendView.as_view()),
    path('users/<int:pk>/reactivate/', v.ReactivateView.as_view()),
    path('users/<int:pk>/roles/', v.UserRolesView.as_view()),
    path('users/<int:pk>/resend-invitation/', v.ResendInvitationView.as_view()),
    path('roles/', v.RoleListView.as_view()),
    path('roles/<slug:slug>/', v.RoleDetailView.as_view()),
    path('permissions/', v.PermissionListView.as_view()),
    path('audit-events/', v.AuditEventListView.as_view()),
]
