from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.views import AdminPagination, PublicView
from accounts.permissions import HasPerm

from . import models as m
from . import serializers as s
from . import services


class AcademicsPermission(BasePermission):
    """Reading unpublished academic records and changing them are separate permissions."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        needed = 'academics.view_unpublished' if request.method in SAFE_METHODS else 'academics.manage'
        return user.has_perm_code(needed)


def programme_of(instance):
    """The programme whose curriculum a record belongs to (for revision history), if any."""
    if isinstance(instance, m.Programme):
        return instance
    for path in ('programme', 'course.programme', 'unit.course.programme'):
        obj = instance
        try:
            for part in path.split('.'):
                obj = getattr(obj, part)
            return obj
        except AttributeError:
            continue
    return None


class AcademicViewSet(viewsets.ModelViewSet):
    """Create, read and update only: academic records are archived or deactivated, never deleted,
    so enrolments and results keep their history."""
    permission_classes = [AcademicsPermission]
    pagination_class = AdminPagination
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    filter_params = {}      # query param -> ORM lookup
    record_revisions = False
    select_related = ()

    def get_queryset(self):
        qs = self.queryset.all()
        if self.select_related:
            qs = qs.select_related(*self.select_related)
        for param, lookup in self.filter_params.items():
            value = self.request.query_params.get(param)
            if value not in (None, ''):
                qs = qs.filter(**{lookup: value})
        return qs

    def _note(self, instance, verb):
        return f'{instance.__class__.__name__} "{instance}" {verb}'

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            self._after_write(instance, 'created')

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            self._after_write(instance, 'updated')

    def _after_write(self, instance, verb):
        if self.record_revisions:
            programme = programme_of(instance)
            if programme is not None:
                services.record_revision(programme, self.request.user, self._note(instance, verb))


class ProgrammeViewSet(AcademicViewSet):
    queryset = m.Programme.objects.prefetch_related('delivery_modes', 'teaching_arrangements')
    serializer_class = s.ProgrammeSerializer
    filter_params = {'status': 'status'}
    record_revisions = True

    def _note(self, instance, verb):
        return f'Programme details {verb}'


def viewset(model, serializer, filters=None, revisions=False, related=()):
    return type(f'{model.__name__}ViewSet', (AcademicViewSet,), {
        'queryset': model.objects.all(), 'serializer_class': serializer, 'filter_params': filters or {},
        'record_revisions': revisions, 'select_related': related})


DeliveryModeViewSet = viewset(m.DeliveryMode, s.DeliveryModeSerializer)
TeachingArrangementViewSet = viewset(m.TeachingArrangement, s.TeachingArrangementSerializer)
SubjectViewSet = viewset(m.Subject, s.SubjectSerializer)
TrackViewSet = viewset(m.Track, s.TrackSerializer, {'programme': 'programme_id'}, True)
LevelViewSet = viewset(m.Level, s.LevelSerializer, {'programme': 'programme_id', 'track': 'track_id'}, True)
AcademicYearViewSet = viewset(m.AcademicYear, s.AcademicYearSerializer)
SemesterViewSet = viewset(m.Semester, s.SemesterSerializer, {'year': 'year_id'})
CohortViewSet = viewset(m.Cohort, s.CohortSerializer, {'programme': 'programme_id', 'status': 'status', 'semester': 'semester_id'})
CourseViewSet = viewset(m.Course, s.CourseSerializer, {'programme': 'programme_id', 'track': 'track_id', 'level': 'level_id'}, True)
CurriculumUnitViewSet = viewset(m.CurriculumUnit, s.CurriculumUnitSerializer, {'course': 'course_id'}, True, ('course__programme',))
LessonViewSet = viewset(m.Lesson, s.LessonSerializer, {'unit': 'unit_id'}, True, ('unit__course__programme',))
ClassGroupViewSet = viewset(m.ClassGroup, s.ClassGroupSerializer, {'cohort': 'cohort_id'})
InstructorAssignmentViewSet = viewset(m.InstructorAssignment, s.InstructorAssignmentSerializer, {'class_group': 'class_group_id', 'instructor': 'instructor_id'})
TimetableSlotViewSet = viewset(m.TimetableSlot, s.TimetableSlotSerializer, {'class_group': 'class_group_id'})
CalendarEventViewSet = viewset(m.CalendarEvent, s.CalendarEventSerializer, {'year': 'year_id', 'semester': 'semester_id'})


class ProgrammeActionView(APIView):
    """publish / unpublish / archive / restore: all require academics.publish."""
    permission_classes = [HasPerm('academics.publish')]
    action = None

    def post(self, request, pk):
        programme = get_object_or_404(m.Programme, pk=pk)
        updated = getattr(services, self.action)(programme, request.user)
        return Response(s.ProgrammeSerializer(updated).data)


def action_view(name):
    return type(f'Programme{name.title()}View', (ProgrammeActionView,), {'action': name})


class ProgrammeRevisionListView(APIView):
    permission_classes = [HasPerm('academics.view_unpublished')]

    def get(self, request, pk):
        programme = get_object_or_404(m.Programme, pk=pk)
        rows = programme.revisions.select_related('changed_by')
        return Response([{'number': r.number, 'note': r.note, 'changed_by': r.changed_by.full_name if r.changed_by else None,
                          'created_at': r.created_at, 'snapshot': r.snapshot} for r in rows])


# ---- Public, read-only, published content only -------------------------------------------------

def _mode(mode):
    return {'slug': mode.slug, 'name': mode.name, 'is_live': mode.is_live}


def public_programme_summary(p):
    modes = [mode for mode in p.delivery_modes.all() if mode.is_active]
    return {
        'slug': p.slug, 'name': p.name, 'tagline': p.tagline, 'pathway': p.pathway, 'summary': p.summary,
        'delivery_modes': [_mode(x) for x in modes],
        'live_only': bool(modes) and all(x.is_live for x in modes),
        'teaching_arrangements': [{'slug': a.slug, 'name': a.name} for a in p.teaching_arrangements.all() if a.is_active],
        'admissions_open': p.accepting_applications(),
    }


def public_programme_detail(p):
    data = public_programme_summary(p)
    resources = {'intro_video_url': p.intro_video_url, 'video_thumbnail_url': p.video_thumbnail_url,
                 'video_captions_url': p.video_captions_url, 'syllabus_url': p.syllabus_url}
    data.update({
        'description': p.description, 'learning_objectives': p.learning_objectives, 'curriculum_topics': p.curriculum_topics,
        'entry_requirements': p.entry_requirements, 'duration': {'text': p.duration_text, 'weeks': p.duration_weeks},
        'resources': {k: (v or None) for k, v in resources.items()},
        'admissions_opens_at': p.admissions_opens_at, 'admissions_closes_at': p.admissions_closes_at,
        'tracks': [{'slug': t.slug, 'name': t.name, 'description': t.description} for t in p.tracks.all() if t.is_active],
        'levels': [{'code': l.code, 'name': l.name, 'sequence': l.sequence, 'track': l.track.slug if l.track else None}
                   for l in p.levels.select_related('track') if l.is_active],
        'open_cohorts': [{'code': c.code, 'name': c.name, 'starts_on': c.starts_on, 'delivery_mode': c.delivery_mode.name,
                          'teaching_arrangement': c.teaching_arrangement.name}
                         for c in p.cohorts.filter(status=m.Cohort.OPEN).select_related('delivery_mode', 'teaching_arrangement')],
    })
    return data


def _published():
    return m.Programme.objects.filter(status=m.Programme.PUBLISHED).prefetch_related('delivery_modes', 'teaching_arrangements')


class PublicProgrammeListView(PublicView):
    def get(self, request):
        response = Response([public_programme_summary(p) for p in _published()])
        response['Cache-Control'] = 'public, max-age=60'
        return response


class PublicProgrammeDetailView(PublicView):
    def get(self, request, slug):
        # Drafts, archived programmes and unknown slugs are indistinguishable: all 404.
        programme = get_object_or_404(_published(), slug=slug)
        response = Response(public_programme_detail(programme))
        response['Cache-Control'] = 'public, max-age=60'
        return response


class PublicCalendarView(PublicView):
    def get(self, request):
        events = m.CalendarEvent.objects.filter(is_public=True).order_by('starts_on')
        response = Response([{'title': e.title, 'kind': e.kind, 'starts_on': e.starts_on, 'ends_on': e.ends_on} for e in events])
        response['Cache-Control'] = 'public, max-age=300'
        return response
