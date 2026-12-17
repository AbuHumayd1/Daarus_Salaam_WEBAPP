from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views as v

router = SimpleRouter()
for prefix, viewset in [
    ('programmes', v.ProgrammeViewSet), ('delivery-modes', v.DeliveryModeViewSet), ('teaching-arrangements', v.TeachingArrangementViewSet),
    ('subjects', v.SubjectViewSet), ('tracks', v.TrackViewSet), ('levels', v.LevelViewSet), ('academic-years', v.AcademicYearViewSet),
    ('semesters', v.SemesterViewSet), ('cohorts', v.CohortViewSet), ('courses', v.CourseViewSet), ('units', v.CurriculumUnitViewSet),
    ('lessons', v.LessonViewSet), ('class-groups', v.ClassGroupViewSet), ('instructor-assignments', v.InstructorAssignmentViewSet),
    ('timetable-slots', v.TimetableSlotViewSet), ('calendar-events', v.CalendarEventViewSet),
]:
    router.register(prefix, viewset, basename=prefix)

staff_patterns = [
    path('programmes/<int:pk>/publish/', v.action_view('publish').as_view()),
    path('programmes/<int:pk>/unpublish/', v.action_view('unpublish').as_view()),
    path('programmes/<int:pk>/archive/', v.action_view('archive').as_view()),
    path('programmes/<int:pk>/restore/', v.action_view('restore').as_view()),
    path('programmes/<int:pk>/revisions/', v.ProgrammeRevisionListView.as_view()),
    path('', include(router.urls)),
]

public_patterns = [
    path('programmes/', v.PublicProgrammeListView.as_view()),
    path('programmes/<slug:slug>/', v.PublicProgrammeDetailView.as_view()),
    path('calendar/', v.PublicCalendarView.as_view()),
]
