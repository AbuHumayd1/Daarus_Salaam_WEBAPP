from datetime import date, timedelta

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from academics import models as m
from academics import services
from accounts.tests.base import ApiTestCase


class AcademicsBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_user('acad@example.com', ['academic_admin'])
        self.sysadmin = self.make_user('root@example.com', ['system_admin'])
        self.instructor = self.make_user('ins@example.com', ['instructor'])
        self.student = self.make_user('stu@example.com', ['student'])
        self.api = self.client_for(self.admin)
        self.live = m.DeliveryMode.objects.get(slug='live')
        self.recorded = m.DeliveryMode.objects.get(slug='recorded')
        self.group = m.TeachingArrangement.objects.get(slug='group')

    def new_programme(self, slug='demo', ready=True, **extra):
        p = m.Programme.objects.create(slug=slug, name=slug.title(), summary='Summary', description='Description', **extra)
        if ready:
            p.delivery_modes.set([self.live])
            p.teaching_arrangements.set([self.group])
        return p


class PermissionTests(AcademicsBase):
    def test_roles_without_permission_cannot_read_or_write(self):
        p = self.new_programme()
        for user in (self.instructor, self.student):
            c = self.client_for(user)
            self.assertEqual(c.get('/api/v1/academics/programmes/').status_code, 403)
            self.assertEqual(c.get(f'/api/v1/academics/programmes/{p.pk}/').status_code, 403)
            self.assertEqual(c.post('/api/v1/academics/programmes/', {'slug': 'x', 'name': 'X'}, format='json').status_code, 403)
            self.assertEqual(c.post(f'/api/v1/academics/programmes/{p.pk}/publish/').status_code, 403)
        self.assertEqual(APIClient().get('/api/v1/academics/programmes/').status_code, 401)

    def test_read_only_staff_can_view_but_not_change(self):
        adm = self.client_for(self.make_user('adm@example.com', ['admissions_officer']))
        p = self.new_programme()
        self.assertEqual(adm.get('/api/v1/academics/programmes/').status_code, 200)
        self.assertEqual(adm.patch(f'/api/v1/academics/programmes/{p.pk}/', {'name': 'Hacked'}, format='json').status_code, 403)
        self.assertEqual(adm.post(f'/api/v1/academics/programmes/{p.pk}/publish/').status_code, 403)

    def test_records_cannot_be_deleted(self):
        p = self.new_programme()
        self.assertEqual(self.api.delete(f'/api/v1/academics/programmes/{p.pk}/').status_code, 405)

    def test_status_cannot_be_set_through_the_edit_endpoint(self):
        p = self.new_programme()
        res = self.api.patch(f'/api/v1/academics/programmes/{p.pk}/', {'status': 'published', 'published_at': '2020-01-01T00:00:00Z'}, format='json')
        self.assertEqual(res.status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.status, 'draft')


class PublicVisibilityTests(AcademicsBase):
    def test_only_published_programmes_are_public(self):
        pub = self.new_programme('pub')
        draft = self.new_programme('draft')
        arch = self.new_programme('arch')
        services.publish(pub, self.admin)
        services.publish(arch, self.admin)
        services.archive(arch, self.admin)
        anon = APIClient()
        listing = anon.get('/api/v1/public/programmes/').json()
        self.assertEqual([p['slug'] for p in listing], ['pub'])
        self.assertEqual(anon.get('/api/v1/public/programmes/pub/').status_code, 200)
        self.assertEqual(anon.get('/api/v1/public/programmes/draft/').status_code, 404)
        self.assertEqual(anon.get('/api/v1/public/programmes/arch/').status_code, 404)
        self.assertEqual(anon.get('/api/v1/public/programmes/missing/').status_code, 404)

    def test_unpublish_removes_it_immediately(self):
        p = self.new_programme()
        services.publish(p, self.admin)
        self.assertEqual(APIClient().get('/api/v1/public/programmes/demo/').status_code, 200)
        services.unpublish(p, self.admin)
        self.assertEqual(APIClient().get('/api/v1/public/programmes/demo/').status_code, 404)

    def test_public_payload_never_includes_staff_data_and_ignores_bad_auth_headers(self):
        p = self.new_programme(intro_video_url='https://cdn.example/v.mp4')
        services.publish(p, self.admin)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION='Bearer garbage')
        body = c.get('/api/v1/public/programmes/demo/')
        self.assertEqual(body.status_code, 200)
        data = body.json()
        for key in ('status', 'created_at', 'updated_at', 'sort_order', 'id'):
            self.assertNotIn(key, data)
        self.assertEqual(data['resources']['intro_video_url'], 'https://cdn.example/v.mp4')
        self.assertIsNone(data['resources']['syllabus_url'])  # unpublished resources stay null, never fabricated

    def test_live_only_is_derived_from_configuration(self):
        p = self.new_programme()
        services.publish(p, self.admin)
        self.assertTrue(APIClient().get('/api/v1/public/programmes/demo/').json()['live_only'])
        p.delivery_modes.add(self.recorded)
        self.assertFalse(APIClient().get('/api/v1/public/programmes/demo/').json()['live_only'])

    def test_admission_window(self):
        now = timezone.now()
        p = self.new_programme(admissions_open=True)
        self.assertFalse(p.accepting_applications())            # still a draft
        services.publish(p, self.admin)
        p.refresh_from_db()
        self.assertTrue(p.accepting_applications())
        p.admissions_opens_at = now + timedelta(days=1)
        self.assertFalse(p.accepting_applications())
        p.admissions_opens_at, p.admissions_closes_at = now - timedelta(days=2), now - timedelta(days=1)
        self.assertFalse(p.accepting_applications())

    def test_only_open_cohorts_of_published_programmes_are_listed(self):
        p = self.new_programme()
        services.publish(p, self.admin)
        for code, status in (('c-open', 'open'), ('c-plan', 'planned'), ('c-run', 'running')):
            m.Cohort.objects.create(programme=p, code=code, name=code, delivery_mode=self.live, teaching_arrangement=self.group, status=status)
        detail = APIClient().get('/api/v1/public/programmes/demo/').json()
        self.assertEqual([c['code'] for c in detail['open_cohorts']], ['c-open'])

    def test_public_calendar_lists_only_public_events(self):
        m.CalendarEvent.objects.create(title='Public', starts_on=date(2027, 1, 1), is_public=True)
        m.CalendarEvent.objects.create(title='Internal', starts_on=date(2027, 1, 2), is_public=False)
        self.assertEqual([e['title'] for e in APIClient().get('/api/v1/public/calendar/').json()], ['Public'])


class PublicationTests(AcademicsBase):
    def test_publish_requires_readiness(self):
        p = self.new_programme(ready=False)
        res = self.api.post(f'/api/v1/academics/programmes/{p.pk}/publish/')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(len(res.json()['problems']), 2)
        p.refresh_from_db()
        self.assertEqual(p.status, 'draft')

    def test_publish_archive_restore_cycle_and_revisions(self):
        p = self.new_programme()
        for action in ('publish', 'unpublish', 'archive'):
            self.assertEqual(self.api.post(f'/api/v1/academics/programmes/{p.pk}/{action}/').status_code, 200, action)
        self.assertEqual(self.api.post(f'/api/v1/academics/programmes/{p.pk}/publish/').status_code, 400)  # must restore first
        self.assertEqual(self.api.post(f'/api/v1/academics/programmes/{p.pk}/restore/').json()['status'], 'draft')
        notes = [r['note'] for r in self.api.get(f'/api/v1/academics/programmes/{p.pk}/revisions/').json()]
        self.assertEqual(notes, ['Restored to draft', 'Archived', 'Unpublished', 'Published'])

    def test_archiving_closes_admissions(self):
        p = self.new_programme(admissions_open=True)
        services.archive(p, self.admin)
        p.refresh_from_db()
        self.assertFalse(p.admissions_open)

    def test_publishing_twice_is_idempotent(self):
        p = self.new_programme()
        services.publish(p, self.admin)
        services.publish(p, self.admin)
        self.assertEqual(p.revisions.count(), 1)


class HistoryTests(AcademicsBase):
    def test_curriculum_changes_are_snapshotted_and_snapshots_are_immutable(self):
        p = self.new_programme()
        res = self.api.post('/api/v1/academics/courses/', {'programme': p.pk, 'code': 'nahw-1', 'name': 'Nahw 1'}, format='json')
        self.assertEqual(res.status_code, 201)
        course = res.json()['id']
        self.api.post('/api/v1/academics/units/', {'course': course, 'title': 'Case endings', 'sequence': 1}, format='json')
        self.api.patch(f'/api/v1/academics/courses/{course}/', {'name': 'Nahw One'}, format='json')
        revs = list(p.revisions.order_by('number'))
        self.assertEqual(len(revs), 3)
        self.assertEqual(revs[0].snapshot['courses'][0]['name'], 'Nahw 1')   # earlier state preserved
        self.assertEqual(revs[2].snapshot['courses'][0]['name'], 'Nahw One')
        self.assertEqual(revs[1].snapshot['courses'][0]['units'], ['Case endings'])
        with self.assertRaises(RuntimeError):
            revs[0].delete()
        revs[0].note = 'edited'
        with self.assertRaises(RuntimeError):
            revs[0].save()

    def test_referenced_records_cannot_be_deleted(self):
        p = self.new_programme()
        m.Course.objects.create(programme=p, code='c', name='C')
        with self.assertRaises(m.models.ProtectedError):
            p.delete()


class ValidationTests(AcademicsBase):
    def test_programme_validation(self):
        bad = {'slug': 'x', 'name': 'X', 'intro_video_url': 'http://insecure.example/v.mp4'}
        self.assertEqual(self.api.post('/api/v1/academics/programmes/', bad, format='json').status_code, 400)
        bad = {'slug': 'x', 'name': 'X', 'learning_objectives': 'not a list'}
        self.assertEqual(self.api.post('/api/v1/academics/programmes/', bad, format='json').status_code, 400)
        bad = {'slug': 'x', 'name': 'X', 'admissions_opens_at': '2027-02-01T00:00:00Z', 'admissions_closes_at': '2027-01-01T00:00:00Z'}
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Programme.objects.create(slug='y', name='Y', admissions_opens_at=timezone.now(), admissions_closes_at=timezone.now() - timedelta(days=1))
        ok = {'slug': 'x', 'name': 'X', 'learning_objectives': ['One', 'Two']}
        self.assertEqual(self.api.post('/api/v1/academics/programmes/', ok, format='json').status_code, 201)
        self.assertEqual(self.api.post('/api/v1/academics/programmes/', ok, format='json').status_code, 400)  # duplicate slug

    def test_level_track_and_progression_rules(self):
        a, b = self.new_programme('a'), self.new_programme('b')
        track_b = m.Track.objects.create(programme=b, slug='t', name='T')
        res = self.api.post('/api/v1/academics/levels/', {'programme': a.pk, 'track': track_b.pk, 'code': 'l1', 'name': 'L1', 'sequence': 1}, format='json')
        self.assertEqual(res.status_code, 400)
        l1 = m.Level.objects.create(programme=a, code='l1', name='L1', sequence=1)
        l2 = m.Level.objects.create(programme=a, code='l2', name='L2', sequence=2, next_level=l1)
        loop = self.api.patch(f'/api/v1/academics/levels/{l1.pk}/', {'next_level': l2.pk}, format='json')
        self.assertEqual(loop.status_code, 400)
        own = self.api.patch(f'/api/v1/academics/levels/{l1.pk}/', {'next_level': l1.pk}, format='json')
        self.assertEqual(own.status_code, 400)
        other = m.Level.objects.create(programme=b, code='z', name='Z', sequence=1)
        self.assertEqual(self.api.patch(f'/api/v1/academics/levels/{l1.pk}/', {'next_level': other.pk}, format='json').status_code, 400)

    def test_level_uniqueness_holds_when_track_is_null(self):
        p = self.new_programme()
        m.Level.objects.create(programme=p, code='l1', name='L1', sequence=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Level.objects.create(programme=p, code='l1', name='Dup', sequence=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Level.objects.create(programme=p, code='l9', name='Dup', sequence=1)

    def test_course_must_be_consistent_with_programme(self):
        a, b = self.new_programme('a'), self.new_programme('b')
        lvl_b = m.Level.objects.create(programme=b, code='l', name='L', sequence=1)
        res = self.api.post('/api/v1/academics/courses/', {'programme': a.pk, 'level': lvl_b.pk, 'code': 'c', 'name': 'C'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_semesters_stay_inside_year_and_do_not_overlap(self):
        year = m.AcademicYear.objects.create(name='2027', starts_on=date(2027, 1, 1), ends_on=date(2027, 12, 31))
        post = lambda n, s, e: self.api.post('/api/v1/academics/semesters/', {'year': year.pk, 'number': n, 'name': f'S{n}', 'starts_on': s, 'ends_on': e}, format='json').status_code
        self.assertEqual(post(1, '2027-01-01', '2027-04-30'), 201)
        self.assertEqual(post(2, '2027-04-01', '2027-08-30'), 400)   # overlap
        self.assertEqual(post(2, '2027-05-01', '2028-01-30'), 400)   # outside the year
        self.assertEqual(post(2, '2027-05-01', '2027-08-30'), 201)
        self.assertEqual(post(3, '2027-09-01', '2027-08-01'), 400)   # ends before it starts

    def test_only_one_current_academic_year(self):
        a = self.api.post('/api/v1/academics/academic-years/', {'name': '2027', 'starts_on': '2027-01-01', 'ends_on': '2027-12-31', 'is_current': True}, format='json').json()
        self.api.post('/api/v1/academics/academic-years/', {'name': '2028', 'starts_on': '2028-01-01', 'ends_on': '2028-12-31', 'is_current': True}, format='json')
        self.assertEqual(m.AcademicYear.objects.filter(is_current=True).get().name, '2028')
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.AcademicYear.objects.filter(pk=a['id']).update(is_current=True)

    def test_cohort_must_use_a_mode_and_arrangement_the_programme_offers(self):
        p = self.new_programme()   # live + group only
        base = {'programme': p.pk, 'code': 'c1', 'name': 'C1', 'delivery_mode': self.live.pk, 'teaching_arrangement': self.group.pk}
        self.assertEqual(self.api.post('/api/v1/academics/cohorts/', base, format='json').status_code, 201)
        self.assertEqual(self.api.post('/api/v1/academics/cohorts/', {**base, 'code': 'c2', 'delivery_mode': self.recorded.pk}, format='json').status_code, 400)
        private = m.TeachingArrangement.objects.get(slug='private')
        self.assertEqual(self.api.post('/api/v1/academics/cohorts/', {**base, 'code': 'c3', 'teaching_arrangement': private.pk}, format='json').status_code, 400)

    def test_cohort_date_constraint(self):
        p = self.new_programme()
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Cohort.objects.create(programme=p, code='x', name='X', delivery_mode=self.live, teaching_arrangement=self.group,
                                    starts_on=date(2027, 5, 1), ends_on=date(2027, 4, 1))

    def test_instructor_assignment_requires_an_active_instructor(self):
        p = self.new_programme()
        cohort = m.Cohort.objects.create(programme=p, code='c', name='C', delivery_mode=self.live, teaching_arrangement=self.group)
        group = m.ClassGroup.objects.create(cohort=cohort, name='G1', teaching_arrangement=self.group)
        post = lambda user: self.api.post('/api/v1/academics/instructor-assignments/', {'instructor': user.pk, 'class_group': group.pk}, format='json')
        self.assertEqual(post(self.student).status_code, 400)
        self.assertEqual(post(self.instructor).status_code, 201)
        self.assertEqual(post(self.instructor).status_code, 400)   # duplicate assignment

    def test_timetable_validation(self):
        p = self.new_programme()
        cohort = m.Cohort.objects.create(programme=p, code='c', name='C', delivery_mode=self.live, teaching_arrangement=self.group)
        group = m.ClassGroup.objects.create(cohort=cohort, name='G1', teaching_arrangement=self.group)
        body = {'class_group': group.pk, 'weekday': 2, 'starts_at': '10:00', 'ends_at': '11:00'}
        self.assertEqual(self.api.post('/api/v1/academics/timetable-slots/', body, format='json').status_code, 201)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.TimetableSlot.objects.create(class_group=group, weekday=2, starts_at='12:00', ends_at='11:00')
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.TimetableSlot.objects.create(class_group=group, weekday=9, starts_at='10:00', ends_at='11:00')


class SeedTests(AcademicsBase):
    def test_seed_creates_unpublished_drafts_only_and_is_idempotent(self):
        call_command('seed_initial_programmes', stdout=open('/dev/null', 'w'))
        call_command('seed_initial_programmes', stdout=open('/dev/null', 'w'))
        self.assertEqual(m.Programme.objects.count(), 4)
        self.assertFalse(m.Programme.objects.exclude(status='draft').exists())
        self.assertEqual(APIClient().get('/api/v1/public/programmes/').json(), [])
        beginner = m.Programme.objects.get(slug='beginner-arabic')
        self.assertEqual(list(beginner.delivery_modes.values_list('slug', flat=True)), ['live'])
        arabic = m.Programme.objects.get(slug='arabic')
        stages = list(arabic.levels.order_by('sequence'))
        self.assertEqual([l.next_level_id for l in stages], [stages[1].pk, stages[2].pk, None])
        self.assertEqual(m.Programme.objects.get(slug='islamic-studies').tracks.count(), 2)
        for p in m.Programme.objects.all():   # no invented operational data
            self.assertEqual((p.duration_text, p.intro_video_url, p.syllabus_url, p.admissions_open), ('', '', '', False))
