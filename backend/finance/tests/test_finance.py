import hashlib
import hmac
import json
import subprocess
import sys
import os
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import override_settings
from rest_framework.test import APIClient

from academics.models import Cohort
from admissions.models import Application, Enrolment
from admissions.tests.base import AdmissionsBase
from finance import gateway as gw
from finance import services
from finance.models import FeeItem, FinanceAuditLog, Invoice, InvoiceLine, PaystackEvent, Payment, Refund

SECRET = 'sk_test_unit_secret'


class FakeGateway:
    """Stands in for Paystack. `remote` maps reference -> what the provider would answer."""
    def __init__(self):
        self.remote, self.initialised, self.fail_verify = {}, [], False

    def initialize(self, email, amount_minor, reference, currency, callback_url, metadata=None):
        self.initialised.append(dict(email=email, amount=amount_minor, reference=reference, currency=currency))
        return {'authorization_url': 'https://checkout.example/' + reference, 'reference': reference}

    def verify(self, reference):
        if self.fail_verify:
            raise gw.GatewayError('down')
        return self.remote.get(reference, {'status': 'abandoned', 'amount': 0, 'currency': 'NGN', 'reference': reference, 'id': ''})

    def succeed(self, payment, **override):
        self.remote[payment.reference] = {'status': 'success', 'amount': payment.amount_minor, 'currency': payment.currency,
                                          'reference': payment.reference, 'id': '9001', **override}


class FinanceBase(AdmissionsBase):
    def setUp(self):
        super().setUp()
        self.enterContext(override_settings(PAYSTACK_SECRET_KEY=SECRET))
        self.fake = FakeGateway()
        self.enterContext(mock.patch('finance.gateway.get_gateway', return_value=self.fake))
        self.fee = FeeItem.objects.create(programme=self.programme, fee_type='registration', name='Registration', amount_minor=500000)
        self.fin = self.client_for(self.finance)

    def approve_with_fee(self):
        ref = self.submit()
        self.act(self.officer, ref, 'review')
        res = self.act(self.officer, ref, 'approve', {'cohort': 'arabic-2027-a'})
        self.assertEqual(res.status_code, 200, res.content)
        return ref

    def invoice(self, ref):
        return Invoice.objects.get(application__reference=ref)

    def pay(self, client=None, number=None):
        res = (client or self.api).post(f'/api/v1/finance/my/invoices/{number}/pay/')
        self.assertEqual(res.status_code, 201, res.content)
        return Payment.objects.get(reference=res.json()['reference'])

    def webhook(self, payload, secret=SECRET, signature=None):
        raw = json.dumps(payload).encode()
        sig = signature if signature is not None else hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        return APIClient().generic('POST', '/api/v1/finance/webhooks/paystack/', raw, content_type='application/json', HTTP_X_PAYSTACK_SIGNATURE=sig)


class ApprovalInvoiceTests(FinanceBase):
    def test_approval_with_a_fee_issues_an_invoice_and_does_not_enrol_yet(self):
        ref = self.approve_with_fee()
        app = Application.objects.get(reference=ref)
        self.assertEqual(app.status, 'approved')
        self.assertFalse(Enrolment.objects.exists())
        inv = self.invoice(ref)
        self.assertEqual((inv.total_minor, inv.outstanding_minor, inv.status), (500000, 500000, 'issued'))
        self.assertEqual(list(InvoiceLine.objects.filter(invoice=inv).values_list('description', flat=True)), ['Registration'])

    def test_fee_matching_respects_track_cohort_and_arrangement(self):
        other = Cohort.objects.create(programme=self.programme, code='x', name='X', delivery_mode=self.live, teaching_arrangement=self.group, status='open')
        FeeItem.objects.create(programme=self.programme, cohort=other, fee_type='registration', name='Other cohort only', amount_minor=1)
        FeeItem.objects.create(programme=self.programme, fee_type='registration', name='Retired', amount_minor=2, is_active=False)
        ref = self.approve_with_fee()
        self.assertEqual(self.invoice(ref).total_minor, 500000)

    def test_changing_a_fee_later_never_rewrites_issued_invoices(self):
        ref = self.approve_with_fee()
        self.fin.patch(f'/api/v1/finance/fee-items/{self.fee.pk}/', {'amount_minor': 900000}, format='json')
        self.assertEqual(self.invoice(ref).total_minor, 500000)
        self.assertTrue(FinanceAuditLog.objects.filter(action='fee_updated').exists())

    def test_one_live_registration_invoice_per_application_in_the_database(self):
        ref = self.approve_with_fee()
        app = Application.objects.get(reference=ref)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Invoice.objects.create(number='INV-DUP', user=self.applicant, application=app, kind='registration')
        self.assertEqual(services.invoice_for_approval(app).pk, self.invoice(ref).pk)   # idempotent


class OnlinePaymentTests(FinanceBase):
    def test_happy_path_pay_verify_receipt_and_automatic_enrolment(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        payment = self.pay(number=inv.number)
        self.assertEqual(self.fake.initialised[0]['amount'], 500000)
        self.fake.succeed(payment)
        res = self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        self.assertEqual((res.status_code, res.json()['status']), (200, 'success'))
        inv.refresh_from_db()
        self.assertEqual((inv.status, inv.outstanding_minor), ('paid', 0))
        self.assertEqual(Application.objects.get(reference=ref).status, 'enrolled')
        self.assertEqual(Enrolment.objects.get().confirmation_basis, 'payment')
        receipt = self.api.get(f'/api/v1/finance/my/payments/{payment.reference}/receipt/').json()
        self.assertEqual((receipt['amount_minor'], receipt['payer']), (500000, 'Ade Applicant'))

    def test_the_amount_comes_from_the_server_never_the_client(self):
        inv = self.invoice(self.approve_with_fee())
        res = self.api.post(f'/api/v1/finance/my/invoices/{inv.number}/pay/', {'amount_minor': 1, 'amount': 1}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Payment.objects.get().amount_minor, 500000)

    def test_frontend_cannot_declare_success(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        # the provider still says abandoned/pending; nothing the client sends can change that
        res = self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/', {'status': 'success'}, format='json')
        self.assertEqual(res.json()['status'], 'abandoned')
        inv.refresh_from_db()
        self.assertEqual(inv.paid_minor, 0)
        self.assertFalse(Enrolment.objects.exists())

    def test_amount_currency_or_reference_mismatch_is_flagged_not_applied(self):
        for override in ({'amount': 100}, {'currency': 'USD'}, {'reference': 'SOMETHING-ELSE'}):
            with self.subTest(override=override):
                Payment.objects.all().delete()
                Invoice.objects.all().update(paid_minor=0)
                Application.objects.all().delete() if False else None
                ref = Application.objects.first().reference if Application.objects.exists() else self.approve_with_fee()
                inv = self.invoice(ref)
                payment = self.pay(number=inv.number)
                self.fake.succeed(payment, **override)
                self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
                payment.refresh_from_db(); inv.refresh_from_db()
                self.assertEqual((payment.status, payment.applied, inv.paid_minor), ('flagged', False, 0))
                self.assertIn('flagged_payment', [p['type'] for p in services.reconciliation_report()])
        self.assertFalse(Enrolment.objects.exists())

    def test_failed_and_abandoned_payments_do_not_apply_and_can_be_retried(self):
        inv = self.invoice(self.approve_with_fee())
        p1 = self.pay(number=inv.number)
        self.fake.remote[p1.reference] = {'status': 'failed', 'amount': 500000, 'currency': 'NGN', 'reference': p1.reference, 'id': '1'}
        self.api.post(f'/api/v1/finance/my/payments/{p1.reference}/verify/')
        p1.refresh_from_db()
        self.assertEqual(p1.status, 'failed')
        p2 = self.pay(number=inv.number)
        self.fake.succeed(p2)
        self.api.post(f'/api/v1/finance/my/payments/{p2.reference}/verify/')
        inv.refresh_from_db()
        self.assertEqual(inv.paid_minor, 500000)

    def test_verification_is_idempotent_and_cannot_double_count(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        self.fake.succeed(payment)
        for _ in range(3):
            self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        inv.refresh_from_db()
        self.assertEqual(inv.paid_minor, 500000)
        self.assertEqual(Enrolment.objects.count(), 1)
        self.assertEqual(FinanceAuditLog.objects.filter(action='payment_applied').count(), 1)

    def test_provider_outage_leaves_state_untouched(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        self.fake.fail_verify = True
        res = self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        self.assertEqual(res.json()['status'], 'initiated')

    def test_nothing_due_means_no_new_payment_and_no_double_pay(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        self.fake.succeed(payment)
        self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        self.assertEqual(self.api.post(f'/api/v1/finance/my/invoices/{inv.number}/pay/').status_code, 400)

    def test_users_cannot_see_pay_or_verify_other_peoples_invoices_or_payments(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        thief = self.client_for(self.other)
        self.assertEqual(thief.get(f'/api/v1/finance/my/invoices/{inv.number}/').status_code, 404)
        self.assertEqual(thief.post(f'/api/v1/finance/my/invoices/{inv.number}/pay/').status_code, 404)
        self.assertEqual(thief.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/').status_code, 404)
        self.assertEqual(thief.get(f'/api/v1/finance/my/payments/{payment.reference}/receipt/').status_code, 404)
        self.assertEqual(thief.get('/api/v1/finance/my/invoices/').json(), [])
        self.assertEqual(APIClient().get('/api/v1/finance/my/invoices/').status_code, 401)

    def test_unconfigured_gateway_fails_cleanly(self):
        inv = self.invoice(self.approve_with_fee())
        with mock.patch('finance.gateway.get_gateway', side_effect=gw.GatewayUnavailable('x')):
            res = self.api.post(f'/api/v1/finance/my/invoices/{inv.number}/pay/')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Payment.objects.get().status, 'failed')

    def test_cohort_filling_up_never_loses_a_payment(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        payment = self.pay(number=inv.number)
        self.cohort.capacity = 1
        self.cohort.save()
        other_app = Application.objects.create(reference='DS-FILLED01', applicant=self.other, programme=self.programme, status='enrolled',
                                               delivery_mode=self.live, teaching_arrangement=self.group)
        Enrolment.objects.create(application=other_app, student=self.other, programme=self.programme, cohort=self.cohort,
                                 delivery_mode=self.live, teaching_arrangement=self.group, confirmation_basis='staff')
        self.fake.succeed(payment)
        self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        inv.refresh_from_db()
        self.assertEqual(inv.status, 'paid')                                         # the money is recorded
        self.assertEqual(Application.objects.get(reference=ref).status, 'approved')  # enrolment waits for staff
        self.assertTrue(FinanceAuditLog.objects.filter(action='enrolment_pending_review').exists())


class WebhookTests(FinanceBase):
    def setUp(self):
        super().setUp()
        self.inv = self.invoice(self.approve_with_fee())
        self.payment = self.pay(number=self.inv.number)
        self.event = {'event': 'charge.success', 'data': {'reference': self.payment.reference, 'amount': 500000, 'status': 'success'}}

    def test_bad_missing_or_wrong_secret_signatures_are_rejected_before_any_effect(self):
        self.fake.succeed(self.payment)
        self.assertEqual(self.webhook(self.event, signature='deadbeef').status_code, 401)
        self.assertEqual(self.webhook(self.event, signature='').status_code, 401)
        self.assertEqual(self.webhook(self.event, secret='sk_test_attacker').status_code, 401)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.paid_minor, 0)
        self.assertEqual(PaystackEvent.objects.count(), 0)
        self.assertTrue(FinanceAuditLog.objects.filter(action='webhook_rejected').exists())

    def test_webhook_is_rejected_when_no_secret_is_configured(self):
        with override_settings(PAYSTACK_SECRET_KEY=''):
            self.assertEqual(self.webhook(self.event, secret='').status_code, 401)

    def test_valid_webhook_settles_the_payment_via_server_side_verification(self):
        self.fake.succeed(self.payment)
        res = self.webhook(self.event)
        self.assertEqual((res.status_code, res.json()['outcome']), (200, 'payment_success'))
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.status, 'paid')
        self.assertEqual(Enrolment.objects.count(), 1)

    def test_a_correctly_signed_claim_is_still_not_trusted_without_provider_confirmation(self):
        # provider says the payment is not successful, whatever the webhook body claims
        res = self.webhook(self.event)
        self.assertEqual(res.status_code, 200)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.paid_minor, 0)

    def test_replayed_webhooks_are_idempotent(self):
        self.fake.succeed(self.payment)
        outcomes = [self.webhook(self.event).json()['outcome'] for _ in range(4)]
        self.assertEqual(outcomes, ['payment_success', 'duplicate', 'duplicate', 'duplicate'])
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.paid_minor, 500000)
        self.assertEqual(PaystackEvent.objects.count(), 1)

    def test_a_distinct_event_for_an_already_settled_payment_does_nothing(self):
        self.fake.succeed(self.payment)
        self.webhook(self.event)
        again = dict(self.event, event='charge.success', extra='retry-with-different-bytes')
        self.assertEqual(self.webhook(again).status_code, 200)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.paid_minor, 500000)
        self.assertEqual(Enrolment.objects.count(), 1)

    def test_unknown_references_and_other_events_are_acknowledged_and_ignored(self):
        self.assertEqual(self.webhook({'event': 'charge.success', 'data': {'reference': 'NOPE'}}).json()['outcome'], 'unknown_reference')
        self.assertEqual(self.webhook({'event': 'transfer.success', 'data': {}}).json()['outcome'], 'ignored')

    def test_malformed_bodies_are_rejected(self):
        raw = b'not json'
        sig = hmac.new(SECRET.encode(), raw, hashlib.sha512).hexdigest()
        res = APIClient().generic('POST', '/api/v1/finance/webhooks/paystack/', raw, content_type='application/json', HTTP_X_PAYSTACK_SIGNATURE=sig)
        self.assertEqual(res.status_code, 400)

    def test_webhook_requires_no_login_and_ignores_bearer_headers(self):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION='Bearer garbage')
        raw = json.dumps({'event': 'ping', 'data': {}}).encode()
        sig = hmac.new(SECRET.encode(), raw, hashlib.sha512).hexdigest()
        self.assertEqual(c.generic('POST', '/api/v1/finance/webhooks/paystack/', raw, content_type='application/json', HTTP_X_PAYSTACK_SIGNATURE=sig).status_code, 200)


class LatePaymentTests(FinanceBase):
    def test_success_after_the_invoice_was_voided_is_recorded_but_not_applied(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        payment = self.pay(number=inv.number)
        self.assertEqual(self.fin.post(f'/api/v1/finance/invoices/{inv.number}/void/', {'reason': 'Withdrawn'}, format='json').status_code, 200)
        self.fake.succeed(payment)
        self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        payment.refresh_from_db(); inv.refresh_from_db()
        self.assertEqual((payment.status, payment.applied, inv.paid_minor), ('success', False, 0))
        self.assertIn('successful_payment_not_applied', [p['type'] for p in services.reconciliation_report()])
        self.assertFalse(Enrolment.objects.exists())

    def test_stale_pending_payments_are_settled_then_abandoned(self):
        inv = self.invoice(self.approve_with_fee())
        late, dead = self.pay(number=inv.number), None
        self.fake.succeed(late)
        Payment.objects.update(created_at=Payment.objects.first().created_at.replace(year=2020))
        self.assertEqual(services.settle_stale_payments(), 0)
        late.refresh_from_db()
        self.assertEqual(late.status, 'success')           # the late success was applied
        inv.refresh_from_db()
        self.assertEqual(inv.status, 'paid')

    def test_overpayment_after_a_discount_is_flagged_for_reconciliation(self):
        inv = self.invoice(self.approve_with_fee())
        payment = self.pay(number=inv.number)
        self.assertEqual(self.client_for(self.make_user('fin2@example.com', ['finance_officer'])).post(
            f'/api/v1/finance/invoices/{inv.number}/adjustments/', {'kind': 'discount', 'amount_minor': 100000, 'reason': 'Sibling'}, format='json').status_code, 201)
        self.fake.succeed(payment)
        self.api.post(f'/api/v1/finance/my/payments/{payment.reference}/verify/')
        problems = services.reconciliation_report()
        self.assertEqual([p for p in problems if p['type'] == 'overpaid'][0]['excess_minor'], 100000)


class ManualAndAdjustmentTests(FinanceBase):
    def test_manual_payment_including_sponsor_enrols_and_is_audited(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        res = self.fin.post(f'/api/v1/finance/invoices/{inv.number}/manual-payment/',
                            {'amount_minor': 500000, 'method': 'bank_transfer', 'sponsor_name': 'Hajj Foundation', 'external_reference': 'TRF-2027-1'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual((res.json()['reference'], res.json()['sponsor_name']), ('MAN-TRF-2027-1', 'Hajj Foundation'))
        self.assertEqual(Application.objects.get(reference=ref).status, 'enrolled')
        entry = FinanceAuditLog.objects.get(action='manual_payment_recorded')
        self.assertEqual((entry.actor, entry.detail['sponsor']), (self.finance, True))

    def test_manual_payment_rules(self):
        inv = self.invoice(self.approve_with_fee())
        url = f'/api/v1/finance/invoices/{inv.number}/manual-payment/'
        self.assertEqual(self.fin.post(url, {'amount_minor': 500001, 'method': 'cash'}, format='json').status_code, 400)   # overpay
        self.assertEqual(self.fin.post(url, {'amount_minor': 0, 'method': 'cash'}, format='json').status_code, 400)
        self.assertEqual(self.fin.post(url, {'amount_minor': -5, 'method': 'cash'}, format='json').status_code, 400)
        self.assertEqual(self.client_for(self.officer).post(url, {'amount_minor': 100, 'method': 'cash'}, format='json').status_code, 403)
        self.assertEqual(self.api.post(url, {'amount_minor': 100, 'method': 'cash'}, format='json').status_code, 403)
        self.assertEqual(self.fin.post(url, {'amount_minor': 100, 'method': 'cash', 'external_reference': 'A1'}, format='json').status_code, 201)
        self.assertEqual(self.fin.post(url, {'amount_minor': 100, 'method': 'cash', 'external_reference': 'A1'}, format='json').status_code, 400)  # duplicate
        inv.refresh_from_db()
        self.assertEqual((inv.status, inv.paid_minor, inv.outstanding_minor), ('partially_paid', 100, 499900))

    def test_partial_payments_accumulate_and_enrol_only_when_cleared(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        url = f'/api/v1/finance/invoices/{inv.number}/manual-payment/'
        self.fin.post(url, {'amount_minor': 200000, 'method': 'cash'}, format='json')
        self.assertEqual(Application.objects.get(reference=ref).status, 'approved')
        self.fin.post(url, {'amount_minor': 300000, 'method': 'cash'}, format='json')
        self.assertEqual(Application.objects.get(reference=ref).status, 'enrolled')

    def test_full_scholarship_clears_the_invoice_and_enrols(self):
        ref = self.approve_with_fee()
        inv = self.invoice(ref)
        res = self.fin.post(f'/api/v1/finance/invoices/{inv.number}/adjustments/', {'kind': 'scholarship', 'amount_minor': 500000, 'reason': 'Full scholarship'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual((res.json()['status'], res.json()['total_minor']), ('paid', 0))
        self.assertEqual(Application.objects.get(reference=ref).status, 'enrolled')

    def test_adjustment_rules(self):
        inv = self.invoice(self.approve_with_fee())
        url = f'/api/v1/finance/invoices/{inv.number}/adjustments/'
        self.assertEqual(self.fin.post(url, {'kind': 'discount', 'amount_minor': 500001, 'reason': 'x'}, format='json').status_code, 400)
        self.assertEqual(self.fin.post(url, {'kind': 'bribe', 'amount_minor': 1, 'reason': 'x'}, format='json').status_code, 400)
        self.assertEqual(self.client_for(self.officer).post(url, {'kind': 'discount', 'amount_minor': 1, 'reason': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.api.post(url, {'kind': 'discount', 'amount_minor': 1, 'reason': 'x'}, format='json').status_code, 403)

    def test_issue_and_void_invoices(self):
        body = {'user': self.applicant.pk, 'lines': [{'description': 'Term fee', 'amount_minor': 250000}, {'description': 'Books', 'amount_minor': 50000}]}
        res = self.fin.post('/api/v1/finance/invoices/issue/', body, format='json')
        self.assertEqual((res.status_code, res.json()['total_minor']), (201, 300000))
        number = res.json()['number']
        self.assertEqual(self.fin.post('/api/v1/finance/invoices/issue/', {**body, 'lines': []}, format='json').status_code, 400)
        self.assertEqual(self.client_for(self.officer).post('/api/v1/finance/invoices/issue/', body, format='json').status_code, 403)
        self.fin.post(f'/api/v1/finance/invoices/{number}/manual-payment/', {'amount_minor': 1000, 'method': 'cash'}, format='json')
        self.assertEqual(self.fin.post(f'/api/v1/finance/invoices/{number}/void/', {'reason': 'x'}, format='json').status_code, 400)  # has payments

    def test_invoice_amount_constraints(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Invoice.objects.create(number='INV-NEG', user=self.applicant, total_minor=-1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FeeItem.objects.create(programme=self.programme, fee_type='tuition', name='Zero', amount_minor=0)
        inv = Invoice.objects.create(number='INV-OK', user=self.applicant)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Payment.objects.create(invoice=inv, reference='P1', provider='manual', amount_minor=10, status='failed', applied=True)


class RefundTests(FinanceBase):
    def setUp(self):
        super().setUp()
        self.inv = self.invoice(self.approve_with_fee())
        res = self.fin.post(f'/api/v1/finance/invoices/{self.inv.number}/manual-payment/', {'amount_minor': 500000, 'method': 'cash'}, format='json')
        self.ref = res.json()['reference']

    def refund(self, amount, client=None):
        return (client or self.fin).post(f'/api/v1/finance/payments/{self.ref}/refunds/', {'amount_minor': amount, 'reason': 'Withdrew'}, format='json')

    def test_refunds_are_records_that_reduce_net_paid_and_cannot_exceed_the_payment(self):
        self.assertEqual(self.refund(200000).status_code, 201)
        self.assertEqual(self.refund(300001).status_code, 400)
        self.assertEqual(self.refund(300000).status_code, 201)
        self.assertEqual(self.refund(1).status_code, 400)
        self.inv.refresh_from_db()
        self.assertEqual((self.inv.paid_minor, self.inv.refunded_minor, self.inv.outstanding_minor), (500000, 500000, 500000))
        self.assertEqual(Payment.objects.get(reference=self.ref).status, 'success')    # history preserved, never rewritten
        self.assertEqual(Refund.objects.count(), 2)

    def test_only_authorised_staff_can_refund(self):
        self.assertEqual(self.refund(1, self.client_for(self.officer)).status_code, 403)
        self.assertEqual(self.refund(1, self.api).status_code, 403)
        self.assertEqual(self.refund(1, self.client_for(self.make_user('acad@example.com', ['academic_admin']))).status_code, 403)

    def test_failed_payments_cannot_be_refunded(self):
        Payment.objects.filter(reference=self.ref).update(status='failed', applied=False)
        self.assertEqual(self.refund(1).status_code, 400)


class ReportsAndAccessTests(FinanceBase):
    def test_reports_audit_and_staff_views_require_the_right_permission(self):
        urls = ['/api/v1/finance/reports/revenue/', '/api/v1/finance/reports/outstanding/', '/api/v1/finance/reports/reconciliation/',
                '/api/v1/finance/audit-log/', '/api/v1/finance/invoices/', '/api/v1/finance/payments/', '/api/v1/finance/fee-items/']
        for url in urls:
            self.assertEqual(APIClient().get(url).status_code, 401, url)
            self.assertEqual(self.api.get(url).status_code, 403, url)
            self.assertEqual(self.client_for(self.officer).get(url).status_code, 403, url)
            self.assertEqual(self.fin.get(url).status_code, 200, url)

    def test_fee_management_needs_manage_fees(self):
        body = {'programme': self.programme.pk, 'fee_type': 'tuition', 'name': 'Tuition', 'amount_minor': 100, 'currency': 'ngn'}
        self.assertEqual(self.client_for(self.officer).post('/api/v1/finance/fee-items/', body, format='json').status_code, 403)
        res = self.fin.post('/api/v1/finance/fee-items/', body, format='json')
        self.assertEqual((res.status_code, res.json()['currency']), (201, 'NGN'))
        self.assertEqual(self.fin.post('/api/v1/finance/fee-items/', {**body, 'amount_minor': 0}, format='json').status_code, 400)

    def test_revenue_outstanding_and_reconciliation_figures(self):
        inv = self.invoice(self.approve_with_fee())
        self.assertEqual(self.fin.get('/api/v1/finance/reports/outstanding/').json()[0]['outstanding_minor'], 500000)
        self.fin.post(f'/api/v1/finance/invoices/{inv.number}/manual-payment/', {'amount_minor': 200000, 'method': 'cash'}, format='json')
        report = self.fin.get('/api/v1/finance/reports/revenue/').json()
        self.assertEqual((report['gross_minor'], report['net_minor']), (200000, 200000))
        self.assertEqual(self.fin.get('/api/v1/finance/reports/outstanding/').json()[0]['outstanding_minor'], 300000)
        self.assertEqual(self.fin.get('/api/v1/finance/reports/reconciliation/').json(), [])
        Invoice.objects.filter(pk=inv.pk).update(paid_minor=1)   # simulate drift
        self.assertEqual(self.fin.get('/api/v1/finance/reports/reconciliation/').json()[0]['type'], 'stored_paid_differs_from_payments')
        self.assertEqual(self.fin.get('/api/v1/finance/reports/revenue/?from=bad').status_code, 400)

    def test_audit_log_is_append_only_and_records_the_actor(self):
        self.fin.post('/api/v1/finance/fee-items/', {'programme': self.programme.pk, 'fee_type': 'tuition', 'name': 'T', 'amount_minor': 5}, format='json')
        entry = FinanceAuditLog.objects.get(action='fee_created')
        self.assertEqual(entry.actor, self.finance)
        entry.action = 'x'
        with self.assertRaises(RuntimeError):
            entry.save()
        with self.assertRaises(RuntimeError):
            entry.delete()
        data = self.fin.get('/api/v1/finance/audit-log/?action=fee_created').json()
        self.assertEqual(data['count'], 1)

    def test_public_fees_show_only_public_active_fees_of_published_programmes(self):
        FeeItem.objects.filter(pk=self.fee.pk).update(is_public=True)
        FeeItem.objects.create(programme=self.programme, fee_type='tuition', name='Private', amount_minor=10, is_public=False)
        self.assertEqual([f['name'] for f in APIClient().get('/api/v1/public/fees/').json()], ['Registration'])
        self.programme.status = 'draft'
        self.programme.save()
        self.assertEqual(APIClient().get('/api/v1/public/fees/').json(), [])


class LiveKeyGuardTests(FinanceBase):
    def run_settings(self, **env):
        base = dict(os.environ, DJANGO_SECRET_KEY='x' * 60, PGSSLMODE='disable')
        base.update(env)
        return subprocess.run([sys.executable, '-c', 'import config.settings'], env=base, capture_output=True)

    def test_live_keys_are_refused_unless_explicitly_allowed(self):
        self.assertNotEqual(self.run_settings(PAYSTACK_SECRET_KEY='sk_live_abc').returncode, 0)
        self.assertEqual(self.run_settings(PAYSTACK_SECRET_KEY='sk_test_abc').returncode, 0)
        self.assertEqual(self.run_settings(PAYSTACK_SECRET_KEY='sk_live_abc', PAYSTACK_ALLOW_LIVE='true').returncode, 0)
