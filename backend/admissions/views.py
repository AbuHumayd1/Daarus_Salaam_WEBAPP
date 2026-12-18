from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import Cohort, DeliveryMode, Level, Programme, TeachingArrangement, Track
from accounts.permissions import HasPerm
from accounts.views import AdminPagination

from . import services
from .models import ApplicantProfile, Application, Enrolment

Apply = HasPerm('applicant.apply')


def _event(e):
    return {'kind': e.kind, 'from': e.from_status, 'to': e.to_status, 'message': e.message, 'at': e.created_at}


def application_payload(a, staff=False):
    data = {
        'reference': a.reference, 'status': a.status, 'programme': {'slug': a.programme.slug, 'name': a.programme.name},
        'track': a.track.slug if a.track else None, 'preferred_cohort': a.preferred_cohort.code if a.preferred_cohort else None,
        'delivery_mode': a.delivery_mode.slug, 'teaching_arrangement': a.teaching_arrangement.slug,
        'motivation': a.motivation, 'prior_learning': a.prior_learning, 'submitted_at': a.submitted_at,
        'decided_at': a.decided_at, 'decision_reason': a.decision_reason, 'created_at': a.created_at,
        'assigned_cohort': a.assigned_cohort.code if a.assigned_cohort else None,
        'open_information_request': next(({'message': r.message, 'requested_at': r.requested_at}
                                          for r in a.information_requests.all() if r.responded_at is None), None),
    }
    events = a.events.all() if staff else [e for e in a.events.all() if e.visible_to_applicant]
    data['history'] = [_event(e) for e in events]
    return data


def staff_payload(a):
    data = application_payload(a, staff=True)
    p = getattr(a.applicant, 'applicant_profile', None)
    data['applicant'] = {'id': a.applicant_id, 'full_name': a.applicant.full_name, 'email': a.applicant.email, 'phone': a.applicant.phone,
                         'country': p.country if p else '', 'is_minor': p.is_minor if p else False,
                         'guardian_name': p.guardian_name if p else '', 'guardian_relationship': p.guardian_relationship if p else '',
                         'guardian_phone': p.guardian_phone if p else '', 'guardian_email': p.guardian_email if p else ''}
    data['notes'] = [{'author': n.author.full_name if n.author else None, 'body': n.body, 'at': n.created_at} for n in a.notes.select_related('author')]
    data['placements'] = [{'level': x.recommended_level.code if x.recommended_level else None, 'notes': x.outcome_notes, 'at': x.assessed_at} for x in a.placements.all()]
    data['information_requests'] = [{'message': r.message, 'response': r.response, 'requested_at': r.requested_at, 'responded_at': r.responded_at} for r in a.information_requests.all()]
    data['assigned_level'] = a.assigned_level.code if a.assigned_level else None
    return data


def base_qs():
    return (Application.objects.select_related('programme', 'track', 'preferred_cohort', 'delivery_mode', 'teaching_arrangement',
                                               'assigned_cohort', 'assigned_level', 'applicant', 'applicant__applicant_profile')
            .prefetch_related('events', 'information_requests', 'notes', 'placements'))


class ProfileSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)

    class Meta:
        model = ApplicantProfile
        fields = ['country', 'city', 'is_minor', 'guardian_name', 'guardian_relationship', 'guardian_phone', 'guardian_email', 'phone']


class ProfileView(APIView):
    permission_classes = [Apply]

    def _data(self, user):
        profile, _ = ApplicantProfile.objects.get_or_create(user=user)
        data = ProfileSerializer(profile).data
        data['phone'] = user.phone
        data['full_name'] = user.full_name
        return data

    def get(self, request):
        return Response(self._data(request.user))

    def put(self, request):
        s = ProfileSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        data = dict(s.validated_data)
        phone = data.pop('phone', None)
        if phone is not None:
            request.user.phone = phone.strip()
            request.user.save(update_fields=['phone'])
        services.save_profile(request.user, data)
        return Response(self._data(request.user))


class DraftSerializer(serializers.Serializer):
    programme = serializers.SlugRelatedField(slug_field='slug', queryset=Programme.objects.filter(status='published'), required=False)
    track = serializers.SlugRelatedField(slug_field='slug', queryset=Track.objects.all(), required=False, allow_null=True)
    preferred_cohort = serializers.SlugRelatedField(slug_field='code', queryset=Cohort.objects.all(), required=False, allow_null=True)
    delivery_mode = serializers.SlugRelatedField(slug_field='slug', queryset=DeliveryMode.objects.all(), required=False)
    teaching_arrangement = serializers.SlugRelatedField(slug_field='slug', queryset=TeachingArrangement.objects.all(), required=False)
    motivation = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    prior_learning = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class ApplicationListView(APIView):
    permission_classes = [Apply]

    def get(self, request):
        return Response([application_payload(a) for a in base_qs().filter(applicant=request.user)])

    def post(self, request):
        s = DraftSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        for required in ('programme', 'delivery_mode', 'teaching_arrangement'):
            if required not in d:
                raise serializers.ValidationError({required: 'This field is required.'})
        app = services.create_draft(request.user, d['programme'], d.get('track'), d.get('preferred_cohort'), d['delivery_mode'],
                                    d['teaching_arrangement'], d.get('motivation', ''), d.get('prior_learning', ''))
        return Response(application_payload(base_qs().get(pk=app.pk)), status=status.HTTP_201_CREATED)


class OwnApplicationMixin:
    permission_classes = [Apply]

    def get_app(self, request, reference):
        # Scoped to the signed-in applicant: someone else's reference is indistinguishable from a missing one.
        return get_object_or_404(base_qs(), reference=reference, applicant=request.user)


class ApplicationDetailView(OwnApplicationMixin, APIView):
    def get(self, request, reference):
        return Response(application_payload(self.get_app(request, reference)))

    def patch(self, request, reference):
        app = self.get_app(request, reference)
        s = DraftSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        data = {k: v for k, v in s.validated_data.items() if k != 'programme'}   # the programme cannot be changed
        services.update_draft(app, request.user, data)
        return Response(application_payload(self.get_app(request, reference)))


class SubmitView(OwnApplicationMixin, APIView):
    def post(self, request, reference):
        services.submit(self.get_app(request, reference), request.user)
        return Response(application_payload(self.get_app(request, reference)))


class WithdrawView(OwnApplicationMixin, APIView):
    def post(self, request, reference):
        services.withdraw(self.get_app(request, reference), request.user)
        return Response(application_payload(self.get_app(request, reference)))


class RespondView(OwnApplicationMixin, APIView):
    def post(self, request, reference):
        text = serializers.CharField(max_length=2000).run_validation(request.data.get('response', ''))
        services.respond_to_information_request(self.get_app(request, reference), request.user, text)
        return Response(application_payload(self.get_app(request, reference)))


# ---- Staff -----------------------------------------------------------------------------------

class StaffListView(APIView):
    permission_classes = [HasPerm('admissions.view_all')]

    def get(self, request):
        qs = base_qs().order_by('-created_at')
        p = request.query_params
        if p.get('status'):
            qs = qs.filter(status=p['status'])
        if p.get('programme'):
            qs = qs.filter(programme__slug=p['programme'])
        if p.get('q'):
            q = p['q'].strip()
            qs = qs.filter(Q(reference__icontains=q) | Q(applicant__email__icontains=q) | Q(applicant__full_name__icontains=q))
        pager = AdminPagination()
        page = pager.paginate_queryset(qs, request)
        rows = [{'reference': a.reference, 'status': a.status, 'programme': a.programme.name, 'applicant': a.applicant.full_name,
                 'email': a.applicant.email, 'submitted_at': a.submitted_at, 'created_at': a.created_at} for a in page]
        return pager.get_paginated_response(rows)


class StaffDetailView(APIView):
    permission_classes = [HasPerm('admissions.view_all')]

    def get(self, request, reference):
        return Response(staff_payload(get_object_or_404(base_qs(), reference=reference)))


class StaffAction(APIView):
    """Each action checks its own permission inside the service as well as via permission_classes."""
    def app(self, reference):
        return get_object_or_404(base_qs(), reference=reference)

    def done(self, reference):
        return Response(staff_payload(self.app(reference)))


class ReviewView(StaffAction):
    permission_classes = [HasPerm('admissions.review')]

    def post(self, request, reference):
        services.start_review(self.app(reference), request.user)
        return self.done(reference)


class RequestInfoView(StaffAction):
    permission_classes = [HasPerm('admissions.review')]

    def post(self, request, reference):
        msg = serializers.CharField(max_length=1000).run_validation(request.data.get('message', ''))
        services.request_information(self.app(reference), request.user, msg)
        return self.done(reference)


class PlacementView(StaffAction):
    permission_classes = [HasPerm('admissions.review')]

    def post(self, request, reference):
        level = None
        if request.data.get('level'):
            level = get_object_or_404(Level, pk=request.data['level'])
        notes = serializers.CharField(max_length=1000, allow_blank=True).run_validation(request.data.get('notes', ''))
        services.record_placement(self.app(reference), request.user, level, notes)
        return self.done(reference)


class NoteView(StaffAction):
    permission_classes = [HasPerm('admissions.notes')]

    def post(self, request, reference):
        body = serializers.CharField(max_length=2000).run_validation(request.data.get('body', ''))
        services.add_note(self.app(reference), request.user, body)
        return self.done(reference)


class ApproveView(StaffAction):
    permission_classes = [HasPerm('admissions.decide')]

    def post(self, request, reference):
        cohort = get_object_or_404(Cohort, code=request.data['cohort']) if request.data.get('cohort') else None
        level = get_object_or_404(Level, pk=request.data['level']) if request.data.get('level') else None
        reason = serializers.CharField(max_length=500, allow_blank=True).run_validation(request.data.get('reason', ''))
        services.approve(self.app(reference), request.user, cohort, level, reason)
        return self.done(reference)


class RejectView(StaffAction):
    permission_classes = [HasPerm('admissions.decide')]

    def post(self, request, reference):
        reason = serializers.CharField(max_length=500).run_validation(request.data.get('reason', ''))
        services.reject(self.app(reference), request.user, reason)
        return self.done(reference)


class EnrolView(StaffAction):
    permission_classes = [HasPerm('admissions.enrol')]

    def post(self, request, reference):
        services.enrol_manually(self.app(reference), request.user)
        return self.done(reference)


class EnrolmentListView(APIView):
    permission_classes = [HasPerm('admissions.view_all')]

    def get(self, request):
        qs = Enrolment.objects.select_related('student', 'programme', 'cohort', 'application')
        if request.query_params.get('cohort'):
            qs = qs.filter(cohort__code=request.query_params['cohort'])
        pager = AdminPagination()
        page = pager.paginate_queryset(qs, request)
        return pager.get_paginated_response([{'student': e.student.full_name, 'email': e.student.email, 'programme': e.programme.name,
                                              'cohort': e.cohort.code, 'status': e.status, 'enrolled_at': e.enrolled_at,
                                              'reference': e.application.reference} for e in page])
