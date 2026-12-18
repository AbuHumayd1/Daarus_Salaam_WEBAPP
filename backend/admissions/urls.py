from django.urls import path

from . import views as v

applicant_patterns = [
    path('profile/', v.ProfileView.as_view()),
    path('applications/', v.ApplicationListView.as_view()),
    path('applications/<str:reference>/', v.ApplicationDetailView.as_view()),
    path('applications/<str:reference>/submit/', v.SubmitView.as_view()),
    path('applications/<str:reference>/withdraw/', v.WithdrawView.as_view()),
    path('applications/<str:reference>/respond/', v.RespondView.as_view()),
]

staff_patterns = [
    path('applications/', v.StaffListView.as_view()),
    path('applications/<str:reference>/', v.StaffDetailView.as_view()),
    path('applications/<str:reference>/review/', v.ReviewView.as_view()),
    path('applications/<str:reference>/request-info/', v.RequestInfoView.as_view()),
    path('applications/<str:reference>/placement/', v.PlacementView.as_view()),
    path('applications/<str:reference>/notes/', v.NoteView.as_view()),
    path('applications/<str:reference>/approve/', v.ApproveView.as_view()),
    path('applications/<str:reference>/reject/', v.RejectView.as_view()),
    path('applications/<str:reference>/enrol/', v.EnrolView.as_view()),
    path('enrolments/', v.EnrolmentListView.as_view()),
]
