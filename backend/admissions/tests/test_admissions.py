from django.db import IntegrityError, transaction
from django.test import override_settings
from rest_framework.test import APIClient

from accounts.models import User
from admissions import services
from admissions.models import Application, ApplicationEvent, Enrolment

from .base import AdmissionsBase


class SwitchAndAccessTests(AdmissionsBase):
    def test_applications_are_closed_until_the_owner_enables_them(self):
        with override_settings(ADMISSIONS_ENABLED=False):
            res = self.api.post('/api/v1/admissions/applications/', self.draft_body(), format='json')
            self.assertEqual(res.status_code, 403)
        self.assertFalse(Application.objects.exists())

    def test_submit_is_also_blocked_when_closed(self):
        ref = self.create_draft()
        self.complete_profile()
        with override_settings(ADMISSIONS_ENABLED=False):
            self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/submit/').status_code, 403)

    def test_anonymous_and_non_applicants_cannot_use_applicant_endpoints(self):
        self.assertEqual(APIClient().get('/api/v1/admissions/applications/').status_code, 401)
        self.assertEqual(self.client_for(self.officer).get('/api/v1/admissions/applications/').status_code, 403)

    def test_applicants_only_see_and_touch_their_own_applications(self):
        ref = self.create_draft()
        theirs = self.client_for(self.other)
        self.assertEqual(theirs.get(f'/api/v1/admissions/applications/{ref}/').status_code, 404)
        self.assertEqual(theirs.patch(f'/api/v1/admissions/applications/{ref}/', {'motivation': 'x'}, format='json').status_code, 404)
        self.assertEqual(theirs.post(f'/api/v1/admissions/applications/{ref}/submit/').status_code, 404)
        self.assertEqual(theirs.post(f'/api/v1/admissions/applications/{ref}/withdraw/').status_code, 404)
        self.assertEqual(theirs.get('/api/v1/admissions/applications/').json(), [])

    def test_applicants_cannot_reach_staff_endpoints(self):
        ref = self.submit()
        for url in ('/api/v1/admissions/staff/applications/', f'/api/v1/admissions/staff/applications/{ref}/', '/api/v1/admissions/staff/enrolments/'):
            self.assertEqual(self.api.get(url).status_code, 403, url)
        for action in ('review', 'approve', 'reject', 'enrol', 'notes', 'request-info', 'placement'):
            self.assertEqual(self.api.post(f'/api/v1/admissions/staff/applications/{ref}/{action}/', {}, format='json').status_code, 403, action)


class DraftTests(AdmissionsBase):
    def test_draft_validation(self):
        post = lambda **kw: self.api.post('/api/v1/admissions/applications/', self.draft_body(**kw), format='json')
        self.assertEqual(post(delivery_mode='recorded').status_code, 400)     # programme is live only
        self.assertEqual(post(teaching_arrangement='private').status_code, 400)
        self.assertEqual(post(programme='missing').status_code, 400)
        self.assertEqual(post(preferred_cohort='nope').status_code, 400)
        self.assertEqual(post().status_code, 201)

    def test_unpublished_or_closed_programmes_are_refused(self):
        self.programme.admissions_open = False
        self.programme.save()
        self.assertEqual(self.api.post('/api/v1/admissions/applications/', self.draft_body(), format='json').status_code, 400)
        self.programme.admissions_open = True
        self.programme.save()
        self.cohort.status = 'planned'
        self.cohort.save()
        self.assertEqual(self.api.post('/api/v1/admissions/applications/', self.draft_body(), format='json').status_code, 400)

    def test_duplicate_active_application_is_rejected_but_allowed_after_withdrawal(self):
        ref = self.create_draft()
        self.assertEqual(self.api.post('/api/v1/admissions/applications/', self.draft_body(), format='json').status_code, 400)
        self.api.post(f'/api/v1/admissions/applications/{ref}/withdraw/')
        self.assertEqual(self.api.post('/api/v1/admissions/applications/', self.draft_body(), format='json').status_code, 201)

    def test_database_blocks_duplicate_active_applications_even_around_the_service(self):
        self.create_draft()
        first = Application.objects.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(reference='DS-DUPLICATE', applicant=self.applicant, programme=self.programme,
                                       delivery_mode=self.live, teaching_arrangement=self.group)
        self.assertEqual(Application.objects.count(), 1, first)

    def test_references_are_unpredictable_and_programme_cannot_be_changed(self):
        a, b = self.create_draft(), self.create_draft(client=self.client_for(self.other))
        self.assertRegex(a, r'^DS-[A-Z2-9]{8}$')
        self.assertNotEqual(a, b)
        self.programme.__class__.objects.create(slug='other', name='Other', status='published')
        self.api.patch(f'/api/v1/admissions/applications/{a}/', {'programme': 'other', 'motivation': 'Hello'}, format='json')
        app = Application.objects.get(reference=a)
        self.assertEqual((app.programme_id, app.motivation), (self.programme.pk, 'Hello'))

    def test_drafts_only_are_editable(self):
        ref = self.submit()
        self.assertEqual(self.api.patch(f'/api/v1/admissions/applications/{ref}/', {'motivation': 'late edit'}, format='json').status_code, 400)


class SubmissionTests(AdmissionsBase):
    def test_profile_must_be_complete(self):
        ref = self.create_draft()
        res = self.api.post(f'/api/v1/admissions/applications/{ref}/submit/')
        self.assertEqual(res.status_code, 400)
        self.assertGreaterEqual(len(res.json()['problems']), 2)
        self.assertEqual(Application.objects.get().status, 'draft')

    def test_minor_needs_guardian_details(self):
        ref = self.create_draft()
        self.complete_profile(is_minor=True)
        self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/submit/').status_code, 400)
        self.complete_profile(is_minor=True, guardian_name='Parent', guardian_relationship='Father', guardian_phone='0801')
        self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/submit/').status_code, 200)

    def test_submit_twice_fails_and_history_is_recorded(self):
        ref = self.submit()
        self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/submit/').status_code, 400)
        kinds = [h['kind'] for h in self.api.get(f'/api/v1/admissions/applications/{ref}/').json()['history']]
        self.assertEqual(kinds, ['draft_created', 'submitted'])

    def test_no_sensitive_fields_are_collected(self):
        fields = {f.name for f in Application._meta.get_fields()} | {f.name for f in User._meta.get_fields()}
        from admissions.models import ApplicantProfile
        fields |= {f.name for f in ApplicantProfile._meta.get_fields()}
        for forbidden in ('date_of_birth', 'dob', 'passport', 'national_id', 'nin', 'bvn', 'id_number', 'religion', 'ethnicity'):
            self.assertNotIn(forbidden, fields)


class ReviewFlowTests(AdmissionsBase):
    def test_full_flow_without_fees_enrols_automatically(self):
        ref = self.submit()
        self.assertEqual(self.act(self.officer, ref, 'review').json()['status'], 'under_review')
        res = self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a', 'reason': 'Welcome'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['status'], 'enrolled')
        enrolment = Enrolment.objects.get()
        self.assertEqual((enrolment.student, enrolment.cohort, enrolment.confirmation_basis), (self.applicant, self.cohort, 'no_fee'))
        self.assertIn('student', User.objects.get(pk=self.applicant.pk).role_slugs())
        me = self.client_for(self.applicant).get('/api/v1/auth/me/').json()
        self.assertEqual(me['dashboard'], '/portal/student')

    def test_state_machine_rejects_illegal_moves(self):
        ref = self.submit()
        self.assertEqual(self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a'}).status_code, 400)   # not reviewed yet
        self.assertEqual(self.act(self.officer, ref, 'reject', {'reason': 'x'}).status_code, 400)
        self.act(self.officer, ref, 'review')
        self.assertEqual(self.act(self.officer, ref, 'review').status_code, 400)
        self.act(self.officer, ref, 'reject', {'reason': 'Not suitable at this time'})
        self.assertEqual(self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a'}).status_code, 400)
        self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/withdraw/').status_code, 400)
        self.assertEqual(Enrolment.objects.count(), 0)

    def test_rejection_reason_visible_to_applicant(self):
        ref = self.submit()
        self.act(self.officer, ref, 'review')
        self.act(self.officer, ref, 'reject', {'reason': 'Please apply to the next intake'})
        body = self.api.get(f'/api/v1/admissions/applications/{ref}/').json()
        self.assertEqual((body['status'], body['decision_reason']), ('rejected', 'Please apply to the next intake'))

    def test_information_request_round_trip(self):
        ref = self.submit()
        self.act(self.officer, ref, 'review')
        self.assertEqual(self.act(self.officer, ref, 'request-info', {'message': 'Which level did you study?'}).json()['status'], 'info_requested')
        body = self.api.get(f'/api/v1/admissions/applications/{ref}/').json()
        self.assertEqual(body['open_information_request']['message'], 'Which level did you study?')
        self.assertEqual(self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a'}).status_code, 400)   # blocked while waiting
        res = self.api.post(f'/api/v1/admissions/applications/{ref}/respond/', {'response': 'Level two'}, format='json')
        self.assertEqual((res.status_code, res.json()['status']), (200, 'under_review'))
        self.assertEqual(self.api.post(f'/api/v1/admissions/applications/{ref}/respond/', {'response': 'again'}, format='json').status_code, 400)

    def test_staff_notes_never_reach_the_applicant(self):
        ref = self.submit()
        self.act(self.officer, ref, 'notes', {'body': 'INTERNAL: weak reference'})
        staff = self.client_for(self.officer).get(f'/api/v1/admissions/staff/applications/{ref}/').json()
        self.assertEqual(staff['notes'][0]['body'], 'INTERNAL: weak reference')
        mine = self.api.get(f'/api/v1/admissions/applications/{ref}/')
        self.assertNotIn('INTERNAL', mine.content.decode())
        self.assertNotIn('note_added', mine.content.decode())
        self.assertNotIn('notes', mine.json())

    def test_placement_assignment_and_level_validation(self):
        from academics.models import Level
        level = Level.objects.create(programme=self.programme, code='l1', name='L1', sequence=1)
        foreign = Level.objects.create(programme=self.programme.__class__.objects.create(slug='z', name='Z'), code='z', name='Z', sequence=1)
        ref = self.submit()
        self.act(self.officer, ref, 'review')
        self.assertEqual(self.act(self.officer, ref, 'placement', {'level': foreign.pk, 'notes': 'x'}).status_code, 400)
        res = self.act(self.officer, ref, 'placement', {'level': level.pk, 'notes': 'Strong reader'})
        self.assertEqual((res.json()['status'], res.json()['assigned_level']), ('placement_pending', 'l1'))
        res = self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a'})
        self.assertEqual(Enrolment.objects.get().level, level)

    def test_permissions_per_action(self):
        ref = self.submit()
        self.assertEqual(self.act(self.finance, ref, 'review').status_code, 403)
        self.act(self.officer, ref, 'review')
        self.assertEqual(self.act(self.finance, ref, 'approve', {'cohort': 'arabic-2027-a'}).status_code, 403)
        self.assertEqual(self.act(self.finance, ref, 'notes', {'body': 'x'}).status_code, 403)
        academic = self.client_for(self.make_user('acad@example.com', ['academic_admin']))
        self.assertEqual(academic.get(f'/api/v1/admissions/staff/applications/{ref}/').status_code, 200)   # read only
        self.assertEqual(academic.post(f'/api/v1/admissions/staff/applications/{ref}/approve/', {}, format='json').status_code, 403)

    def test_staff_list_search_and_filter(self):
        ref = self.submit()
        c = self.client_for(self.officer)
        self.assertEqual(c.get('/api/v1/admissions/staff/applications/?q=ade').json()['count'], 1)
        self.assertEqual(c.get('/api/v1/admissions/staff/applications/?status=approved').json()['count'], 0)
        self.assertEqual(c.get(f'/api/v1/admissions/staff/applications/?q={ref[:6]}').json()['count'], 1)


class CohortAndEnrolmentTests(AdmissionsBase):
    def test_cohort_must_be_open_and_belong_to_the_programme(self):
        ref = self.submit()
        self.act(self.officer, ref, 'review')
        from academics.models import Cohort, Programme
        other = Programme.objects.create(slug='o', name='O', status='published')
        foreign = Cohort.objects.create(programme=other, code='foreign', name='F', delivery_mode=self.live, teaching_arrangement=self.group, status='open')
        closed = Cohort.objects.create(programme=self.programme, code='closed', name='C', delivery_mode=self.live, teaching_arrangement=self.group, status='closed')
        for code in ('foreign', 'closed'):
            self.assertEqual(self.act(self.officer, ref, 'approve', {'cohort': code}).status_code, 400, code)
        self.assertEqual(self.act(self.officer, ref, 'approve', {}).status_code, 200)   # falls back to the preferred cohort

    def test_capacity_is_enforced(self):
        self.cohort.capacity = 1
        self.cohort.save()
        first = self.approved()
        self.assertEqual(Application.objects.get(reference=first).status, 'enrolled')
        second = self.submit(client=self.client_for(self.other))
        self.act(self.officer, second, 'review')
        res = self.act(self.officer, second, 'approve', {'cohort': 'arabic-2027-a'})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Enrolment.objects.count(), 1)
        self.assertEqual(Application.objects.get(reference=second).status, 'under_review')   # failed approval changed nothing

    def test_confirm_enrolment_is_idempotent(self):
        ref = self.approved()
        app = Application.objects.get(reference=ref)
        again = services.confirm_enrolment(app)
        self.assertEqual(again.pk, Enrolment.objects.get().pk)
        self.assertEqual(ApplicationEvent.objects.filter(application=app, kind='enrolled').count(), 1)

    def test_database_prevents_duplicate_live_enrolments(self):
        ref = self.approved()
        e = Enrolment.objects.get()
        other_cohort = self.cohort.__class__.objects.create(programme=self.programme, code='c2', name='C2', delivery_mode=self.live,
                                                            teaching_arrangement=self.group, status='open')
        app2 = Application.objects.create(reference='DS-OTHER001', applicant=self.applicant, programme=self.programme, status='approved',
                                          delivery_mode=self.live, teaching_arrangement=self.group)
        for cohort in (self.cohort, other_cohort):   # same programme (any cohort) and same cohort are both blocked
            with self.assertRaises(IntegrityError), transaction.atomic():
                Enrolment.objects.create(application=app2, student=self.applicant, programme=self.programme, cohort=cohort,
                                         delivery_mode=self.live, teaching_arrangement=self.group, confirmation_basis='staff')
        self.assertEqual(Enrolment.objects.count(), 1, e)

    def test_withdrawn_enrolment_allows_a_new_one(self):
        self.approved()
        Enrolment.objects.update(status='withdrawn')
        app = Application.objects.create(reference='DS-NEWAPP01', applicant=self.applicant, programme=self.programme, status='enrolled',
                                         delivery_mode=self.live, teaching_arrangement=self.group)
        Enrolment.objects.create(application=app, student=self.applicant, programme=self.programme, cohort=self.cohort,
                                 delivery_mode=self.live, teaching_arrangement=self.group, confirmation_basis='staff')
        self.assertEqual(Enrolment.objects.filter(status='active').count(), 1)

    def test_application_history_is_append_only(self):
        self.submit()
        event = ApplicationEvent.objects.first()
        event.message = 'tampered'
        with self.assertRaises(RuntimeError):
            event.save()
        with self.assertRaises(RuntimeError):
            event.delete()

    def test_staff_enrolment_list(self):
        self.approved()
        data = self.client_for(self.officer).get('/api/v1/admissions/staff/enrolments/').json()
        self.assertEqual((data['count'], data['results'][0]['cohort']), (1, 'arabic-2027-a'))
        self.assertEqual(self.client_for(self.finance).get('/api/v1/admissions/staff/enrolments/').status_code, 403)
