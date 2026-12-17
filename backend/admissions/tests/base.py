from django.test import override_settings

from academics import models as m
from academics import services as academic_services
from accounts.tests.base import ApiTestCase


class AdmissionsBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(override_settings(ADMISSIONS_ENABLED=True))
        self.officer = self.make_user('officer@example.com', ['admissions_officer'])
        self.inst = self.make_user('inst@example.com', ['institute_admin'])
        self.finance = self.make_user('fin@example.com', ['finance_officer'])
        self.applicant = self.make_user('app@example.com', ['applicant'], name='Ade Applicant')
        self.other = self.make_user('other@example.com', ['applicant'])
        self.live = m.DeliveryMode.objects.get(slug='live')
        self.recorded = m.DeliveryMode.objects.get(slug='recorded')
        self.group = m.TeachingArrangement.objects.get(slug='group')
        self.programme = m.Programme.objects.create(slug='arabic', name='Arabic Programme', summary='s', description='d', admissions_open=True)
        self.programme.delivery_modes.set([self.live])
        self.programme.teaching_arrangements.set([self.group])
        academic_services.publish(self.programme, self.inst)
        self.cohort = m.Cohort.objects.create(programme=self.programme, code='arabic-2027-a', name='Arabic 2027 A', delivery_mode=self.live,
                                              teaching_arrangement=self.group, status='open', capacity=2)
        self.api = self.client_for(self.applicant)

    def complete_profile(self, client=None, **extra):
        client = client or self.api
        body = {'country': 'Nigeria', 'phone': '08000000000', **extra}
        return client.put('/api/v1/admissions/profile/', body, format='json')

    def draft_body(self, **extra):
        return {'programme': 'arabic', 'delivery_mode': 'live', 'teaching_arrangement': 'group', 'preferred_cohort': 'arabic-2027-a', **extra}

    def create_draft(self, client=None, **extra):
        res = (client or self.api).post('/api/v1/admissions/applications/', self.draft_body(**extra), format='json')
        assert res.status_code == 201, res.content
        return res.json()['reference']

    def submit(self, client=None, reference=None):
        client = client or self.api
        reference = reference or self.create_draft(client)
        self.complete_profile(client)
        res = client.post(f'/api/v1/admissions/applications/{reference}/submit/')
        assert res.status_code == 200, res.content
        return reference

    def staff(self, user):
        return self.client_for(user)

    def act(self, user, reference, action, body=None):
        return self.client_for(user).post(f'/api/v1/admissions/staff/applications/{reference}/{action}/', body or {}, format='json')

    def approved(self, reference=None):
        reference = reference or self.submit()
        self.act(self.officer, reference, 'review')
        res = self.act(self.officer, reference, 'approve', {'cohort': 'arabic-2027-a'})
        assert res.status_code == 200, res.content
        return reference
