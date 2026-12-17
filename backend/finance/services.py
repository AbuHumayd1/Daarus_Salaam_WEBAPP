import hashlib
import hmac
import json
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from . import gateway as gw
from .models import Adjustment, FeeItem, FinanceAuditLog, Invoice, InvoiceLine, PaystackEvent, Payment, Refund


def audit(action, actor=None, obj_type='', obj_ref='', **detail):
    return FinanceAuditLog.objects.create(actor=actor, action=action, object_type=obj_type, object_ref=str(obj_ref), detail=detail)


def _need(actor, code):
    if actor is None or not actor.has_perm_code(code):
        raise PermissionDenied()


def _token(prefix, n=10):
    return prefix + secrets.token_hex(n).upper()


# ---- Invoices --------------------------------------------------------------------------------

def recalc(invoice):
    """Recompute every derived figure from the line, adjustment, payment and refund rows (the source of truth)."""
    subtotal = invoice.lines.aggregate(s=Sum('amount_minor'))['s'] or 0
    discount = invoice.adjustments.aggregate(s=Sum('amount_minor'))['s'] or 0
    paid = invoice.payments.filter(applied=True).aggregate(s=Sum('amount_minor'))['s'] or 0
    refunded = Refund.objects.filter(payment__invoice=invoice, payment__applied=True).aggregate(s=Sum('amount_minor'))['s'] or 0
    invoice.subtotal_minor, invoice.discount_minor = subtotal, discount
    invoice.total_minor = max(subtotal - discount, 0)
    invoice.paid_minor, invoice.refunded_minor = paid, refunded
    if invoice.status != Invoice.VOID:
        net = paid - refunded
        invoice.status = Invoice.PAID if (invoice.total_minor == 0 or net >= invoice.total_minor) else (Invoice.PARTIAL if net > 0 else Invoice.ISSUED)
    invoice.save()
    return invoice


def _lock(invoice):
    return Invoice.objects.select_for_update(of=('self',)).select_related('application', 'user').get(pk=invoice.pk)


def _create_invoice(user, lines, currency, kind='tuition', application=None, due_date=None, issued_by=None):
    for _ in range(5):
        try:
            with transaction.atomic():
                invoice = Invoice.objects.create(number=_token('INV-', 5), user=user, application=application, kind=kind,
                                                 currency=currency, due_date=due_date, issued_by=issued_by)
                for description, amount, fee_item in lines:
                    InvoiceLine.objects.create(invoice=invoice, description=description, amount_minor=amount, fee_item=fee_item)
                return recalc(invoice)
        except IntegrityError as exc:
            if 'one_live_invoice_per_application_kind' in str(exc):
                raise
    raise ValidationError({'detail': 'Could not create the invoice.'})


def matching_fees(application, fee_type):
    qs = FeeItem.objects.filter(programme=application.programme, fee_type=fee_type, is_active=True)
    qs = qs.filter(Q(track__isnull=True) | Q(track=application.track), Q(cohort__isnull=True) | Q(cohort=application.assigned_cohort),
                   Q(teaching_arrangement__isnull=True) | Q(teaching_arrangement=application.teaching_arrangement))
    return list(qs)


def invoice_for_approval(application, actor=None):
    """Issue the registration invoice for a newly approved application, or return None when nothing is due.
    Idempotent: an existing live invoice is returned as is."""
    existing = Invoice.objects.filter(application=application, kind=FeeItem.REGISTRATION).exclude(status=Invoice.VOID).first()
    if existing:
        return existing
    fees = matching_fees(application, FeeItem.REGISTRATION)
    if not fees:
        return None
    currencies = {f.currency for f in fees}
    if len(currencies) != 1:
        raise ValidationError({'detail': 'Registration fees for this programme use mixed currencies; correct the fee records.'})
    invoice = _create_invoice(application.applicant, [(f.name, f.amount_minor, f) for f in fees], currencies.pop(),
                              kind=FeeItem.REGISTRATION, application=application, issued_by=actor)
    audit('invoice_issued', actor, 'invoice', invoice.number, total=invoice.total_minor, application=application.reference)
    return invoice


def amount_outstanding(application):
    return sum(i.outstanding_minor for i in Invoice.objects.filter(application=application).exclude(status=Invoice.VOID))


@transaction.atomic
def issue_invoice(actor, user, lines, currency=None, due_date=None):
    _need(actor, 'finance.issue_invoice')
    if not lines:
        raise ValidationError({'lines': 'At least one line is required.'})
    invoice = _create_invoice(user, [(l['description'], l['amount_minor'], None) for l in lines], currency or settings.DEFAULT_CURRENCY,
                              due_date=due_date, issued_by=actor)
    audit('invoice_issued', actor, 'invoice', invoice.number, total=invoice.total_minor, user=user.pk)
    return invoice


@transaction.atomic
def void_invoice(actor, invoice, reason):
    _need(actor, 'finance.issue_invoice')
    invoice = _lock(invoice)
    if invoice.payments.filter(applied=True).exists():
        raise ValidationError({'detail': 'This invoice has payments. Record refunds before voiding it.'})
    invoice.status = Invoice.VOID
    recalc(invoice)
    audit('invoice_voided', actor, 'invoice', invoice.number, reason=reason)
    return invoice


@transaction.atomic
def add_adjustment(actor, invoice, kind, amount_minor, reason):
    _need(actor, 'finance.discount_approve')
    invoice = _lock(invoice)
    if invoice.status == Invoice.VOID:
        raise ValidationError({'detail': 'This invoice is void.'})
    if amount_minor > invoice.subtotal_minor - invoice.discount_minor:
        raise ValidationError({'amount_minor': 'The adjustment is larger than the remaining invoice amount.'})
    Adjustment.objects.create(invoice=invoice, kind=kind, amount_minor=amount_minor, reason=reason, approved_by=actor)
    recalc(invoice)
    audit('adjustment_added', actor, 'invoice', invoice.number, kind=kind, amount=amount_minor, reason=reason)
    _maybe_enrol(invoice)
    return invoice


def _maybe_enrol(invoice):
    """When an approved application's required fees are cleared, confirm the enrolment.
    A failure here (e.g. the cohort filled up) never undoes the payment; it is logged for staff."""
    app = invoice.application
    if app is None or app.status != 'approved' or amount_outstanding(app) > 0:
        return
    from admissions import services as admissions
    try:
        with transaction.atomic():
            admissions.confirm_enrolment(app, None, basis='payment')
    except ValidationError as exc:
        audit('enrolment_pending_review', None, 'application', app.reference, problem=str(exc.detail))


# ---- Online payment --------------------------------------------------------------------------

def start_payment(user, invoice):
    with transaction.atomic():
        invoice = _lock(invoice)
        if invoice.user_id != user.pk:
            raise PermissionDenied()
        amount = invoice.outstanding_minor
        if invoice.status in (Invoice.VOID, Invoice.PAID) or amount <= 0:
            raise ValidationError({'detail': 'Nothing is due on this invoice.'})
        payment = Payment.objects.create(invoice=invoice, reference=_token('DSP-', 12), provider='paystack',
                                         amount_minor=amount, currency=invoice.currency, recorded_by=None)
    try:
        init = gw.get_gateway().initialize(user.email, amount, payment.reference, invoice.currency,
                                           settings.PAYSTACK_CALLBACK_URL, {'invoice': invoice.number})
    except gw.GatewayUnavailable:
        Payment.objects.filter(pk=payment.pk).update(status=Payment.FAILED, reconciliation_note='gateway not configured')
        raise ValidationError({'detail': 'Online payment is not available right now.'})
    except gw.GatewayError:
        Payment.objects.filter(pk=payment.pk).update(status=Payment.FAILED, reconciliation_note='initialisation failed')
        raise ValidationError({'detail': 'The payment provider could not be reached. Please try again.'})
    audit('payment_initiated', user, 'payment', payment.reference, amount=amount, invoice=invoice.number)
    return payment, init['authorization_url']


def verify_and_apply(reference, actor=None):
    """Authoritative, idempotent settlement of a payment. The browser's claim of success is never used:
    the provider is asked, and amount, currency and reference must all match what we recorded."""
    try:
        payment_id = Payment.objects.values_list('pk', flat=True).get(reference=reference, provider='paystack')
    except Payment.DoesNotExist:
        return None
    try:
        remote = gw.get_gateway().verify(reference)
    except gw.GatewayError:
        return Payment.objects.get(pk=payment_id)   # leave state untouched; a retry or the webhook will settle it
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if payment.status in (Payment.SUCCESS, Payment.FLAGGED):
            return payment    # already settled: replays and duplicate webhooks do nothing
        invoice = _lock(payment.invoice)
        if remote['status'] in ('failed', 'reversed'):
            payment.status = Payment.FAILED
            payment.save(update_fields=['status'])
            audit('payment_failed', actor, 'payment', reference)
            return payment
        if remote['status'] in ('abandoned',):
            payment.status = Payment.ABANDONED
            payment.save(update_fields=['status'])
            return payment
        if remote['status'] != 'success':
            return payment    # still pending at the provider
        if (remote['reference'] != payment.reference or remote['amount'] != payment.amount_minor
                or (remote['currency'] or '').upper() != payment.currency):
            payment.status = Payment.FLAGGED
            payment.reconciliation_note = 'Provider amount, currency or reference did not match; not applied.'
            payment.save(update_fields=['status', 'reconciliation_note'])
            audit('payment_mismatch', actor, 'payment', reference, expected=payment.amount_minor, got=remote['amount'])
            return payment
        payment.status, payment.paid_at = Payment.SUCCESS, timezone.now()
        payment.provider_transaction_id = remote['id']
        payment.receipt_number = _token('RCT-', 5)
        if invoice.status == Invoice.VOID:
            payment.reconciliation_note = 'Paid after the invoice was voided: needs refund or reallocation.'
            payment.save()
            audit('late_payment_unapplied', actor, 'payment', reference, invoice=invoice.number)
            return payment
        payment.applied = True
        payment.save()
        recalc(invoice)
        if invoice.paid_minor - invoice.refunded_minor > invoice.total_minor:
            payment.reconciliation_note = 'Invoice overpaid: needs refund or credit.'
            payment.save(update_fields=['reconciliation_note'])
        audit('payment_applied', actor, 'payment', reference, amount=payment.amount_minor, invoice=invoice.number)
        _maybe_enrol(invoice)
        return payment


def verify_signature(raw_body, signature):
    secret = settings.PAYSTACK_SECRET_KEY
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


def handle_webhook(raw_body, signature):
    """Returns (http_status, outcome). Unsigned or badly signed requests are rejected before any parsing."""
    if not verify_signature(raw_body, signature):
        audit('webhook_rejected', None, 'webhook', '', reason='bad_signature')
        return 401, 'bad_signature'
    try:
        body = json.loads(raw_body.decode())
        event, data = str(body.get('event', ''))[:60], body.get('data') or {}
        reference = str(data.get('reference', ''))[:64]
    except (ValueError, AttributeError):
        return 400, 'bad_payload'
    digest = hashlib.sha256(raw_body).hexdigest()
    try:
        with transaction.atomic():
            record = PaystackEvent.objects.create(body_sha256=digest, event=event, reference=reference)
    except IntegrityError:
        return 200, 'duplicate'     # a retry of something already processed
    if event.startswith('charge.') and reference:
        payment = verify_and_apply(reference)
        outcome = f'payment_{payment.status}' if payment else 'unknown_reference'
    else:
        outcome = 'ignored'
    PaystackEvent.objects.filter(pk=record.pk).update(outcome=outcome)
    return 200, outcome


# ---- Manual payments and refunds -------------------------------------------------------------

@transaction.atomic
def record_manual_payment(actor, invoice, amount_minor, method, note='', sponsor_name='', external_reference=''):
    _need(actor, 'finance.record_payment')
    invoice = _lock(invoice)
    if invoice.status == Invoice.VOID:
        raise ValidationError({'detail': 'This invoice is void.'})
    if amount_minor > invoice.outstanding_minor:
        raise ValidationError({'amount_minor': 'The payment is more than the outstanding balance.'})
    reference = ('MAN-' + external_reference.strip()[:30]) if external_reference.strip() else _token('MAN-', 8)
    if Payment.objects.filter(reference=reference).exists():
        raise ValidationError({'external_reference': 'A payment with this reference has already been recorded.'})
    payment = Payment.objects.create(invoice=invoice, reference=reference, provider='manual', method=method[:40], amount_minor=amount_minor,
                                     currency=invoice.currency, status=Payment.SUCCESS, applied=True, paid_at=timezone.now(),
                                     receipt_number=_token('RCT-', 5), recorded_by=actor, note=note[:300], sponsor_name=sponsor_name[:150])
    recalc(invoice)
    audit('manual_payment_recorded', actor, 'payment', payment.reference, amount=amount_minor, invoice=invoice.number, method=method, sponsor=bool(sponsor_name))
    _maybe_enrol(invoice)
    return payment


@transaction.atomic
def record_refund(actor, payment, amount_minor, reason):
    """Records a refund that has been (or is being) paid out. Money movement itself happens outside the system."""
    _need(actor, 'finance.refund')
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != Payment.SUCCESS:
        raise ValidationError({'detail': 'Only successful payments can be refunded.'})
    already = payment.refunds.aggregate(s=Sum('amount_minor'))['s'] or 0
    if amount_minor > payment.amount_minor - already:
        raise ValidationError({'amount_minor': 'The refund is more than what remains refundable on this payment.'})
    refund = Refund.objects.create(payment=payment, amount_minor=amount_minor, reason=reason, recorded_by=actor)
    recalc(_lock(payment.invoice))
    audit('refund_recorded', actor, 'payment', payment.reference, amount=amount_minor, reason=reason)
    return refund


# ---- Reports and reconciliation --------------------------------------------------------------

def revenue_report(start, end):
    qs = Payment.objects.filter(status=Payment.SUCCESS, paid_at__date__gte=start, paid_at__date__lte=end)
    by_day = {}
    for p in qs:
        key = p.paid_at.date().isoformat()
        by_day[key] = by_day.get(key, 0) + p.amount_minor
    refunds = Refund.objects.filter(created_at__date__gte=start, created_at__date__lte=end).aggregate(s=Sum('amount_minor'))['s'] or 0
    gross = sum(by_day.values())
    return {'from': start, 'to': end, 'gross_minor': gross, 'refunds_minor': refunds, 'net_minor': gross - refunds,
            'by_day': [{'date': d, 'amount_minor': a} for d, a in sorted(by_day.items())],
            'by_provider': list(qs.values('provider').annotate(total=Sum('amount_minor')).order_by('provider'))}


def reconciliation_report():
    problems = []
    for inv in Invoice.objects.exclude(status=Invoice.VOID):
        paid = inv.payments.filter(applied=True).aggregate(s=Sum('amount_minor'))['s'] or 0
        if paid != inv.paid_minor:
            problems.append({'type': 'stored_paid_differs_from_payments', 'invoice': inv.number, 'stored': inv.paid_minor, 'actual': paid})
        if inv.paid_minor - inv.refunded_minor > inv.total_minor:
            problems.append({'type': 'overpaid', 'invoice': inv.number, 'excess_minor': inv.paid_minor - inv.refunded_minor - inv.total_minor})
    for p in Payment.objects.filter(status=Payment.FLAGGED):
        problems.append({'type': 'flagged_payment', 'payment': p.reference, 'note': p.reconciliation_note})
    for p in Payment.objects.filter(status=Payment.SUCCESS, applied=False):
        problems.append({'type': 'successful_payment_not_applied', 'payment': p.reference, 'note': p.reconciliation_note})
    stale = timezone.now() - timedelta(hours=24)
    for p in Payment.objects.filter(status=Payment.INITIATED, created_at__lt=stale):
        problems.append({'type': 'stale_initiated_payment', 'payment': p.reference})
    return problems


def outstanding_balances():
    return [{'invoice': i.number, 'user': i.user.email, 'outstanding_minor': i.outstanding_minor, 'currency': i.currency, 'due_date': i.due_date}
            for i in Invoice.objects.exclude(status__in=(Invoice.VOID, Invoice.PAID)).select_related('user') if i.outstanding_minor > 0]


def settle_stale_payments(older_than_hours=24):
    """Ask the provider about long-pending payments (late successes are applied), then mark the rest abandoned."""
    cutoff = timezone.now() - timedelta(hours=older_than_hours)
    count = 0
    for ref in Payment.objects.filter(status=Payment.INITIATED, provider='paystack', created_at__lt=cutoff).values_list('reference', flat=True):
        payment = verify_and_apply(ref)
        if payment and payment.status == Payment.INITIATED:
            Payment.objects.filter(pk=payment.pk, status=Payment.INITIATED).update(status=Payment.ABANDONED)
            count += 1
    return count
