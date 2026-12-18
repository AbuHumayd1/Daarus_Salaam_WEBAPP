import secrets

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from academics.models import Cohort, Programme
from accounts.models import Role, UserRole

from .models import (ApplicantProfile, Application, ApplicationEvent, Enrolment, InformationRequest, PlacementAssessment,
                     StaffNote)

_REF_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'   # no look-alike characters


def new_reference():
    return 'DS-' + ''.join(secrets.choice(_REF_ALPHABET) for _ in range(8))


def require_open():
    """Master switch: public applications stay closed until the owner approves the admissions policy."""
    if not settings.ADMISSIONS_ENABLED:
        raise PermissionDenied('Online applications are not open yet.')


def log(application, kind, actor=None, message='', from_status='', to_status='', visible=True):
    return ApplicationEvent.objects.create(application=application, kind=kind, actor=actor, message=message[:500],
                                           from_status=from_status, to_status=to_status, visible_to_applicant=visible)


def notify(application, subject, body):
    """Plain, low-detail email to the applicant; never includes staff notes."""
    user = application.applicant
    send_mail(subject, f'Assalamu alaykum {user.full_name},\n\n{body}\n\nApplication reference: {application.reference}\n'
                       f'Sign in to view details: {settings.FRONTEND_BASE_URL}/apply',
              settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)


def move(application, new_status, actor, kind, message='', visible=True):
    """The only way status changes: validates the transition and records history. Caller holds a row lock."""
    if not application.can_move_to(new_status):
        raise ValidationError({'detail': f'An application that is {application.get_status_display().lower()} cannot become {new_status.replace("_", " ")}.'})
    old = application.status
    application.status = new_status
    application.save(update_fields=['status', 'updated_at'])
    log(application, kind, actor, message, old, new_status, visible)


def lock(application):
    return Application.objects.select_for_update(of=('self',)).select_related('programme', 'applicant').get(pk=application.pk)


# ---- Applicant -------------------------------------------------------------------------------

def save_profile(user, data):
    profile, _ = ApplicantProfile.objects.get_or_create(user=user)
    for key, value in data.items():
        setattr(profile, key, value)
    profile.save()
    return profile


def _check_choices(programme, track, cohort, mode, arrangement):
    if track is not None and track.programme_id != programme.pk:
        raise ValidationError({'track': 'This track does not belong to the selected programme.'})
    if not programme.delivery_modes.filter(pk=mode.pk, is_active=True).exists():
        raise ValidationError({'delivery_mode': 'This programme is not offered in that delivery mode.'})
    if not programme.teaching_arrangements.filter(pk=arrangement.pk, is_active=True).exists():
        raise ValidationError({'teaching_arrangement': 'This programme is not offered with that teaching arrangement.'})
    if cohort is not None:
        if cohort.programme_id != programme.pk or not cohort.is_open_for_admission:
            raise ValidationError({'preferred_cohort': 'This cohort is not open for admission.'})
        if track is not None and cohort.track_id not in (None, track.pk):
            raise ValidationError({'preferred_cohort': 'This cohort is for a different track.'})


def create_draft(user, programme, track, cohort, mode, arrangement, motivation='', prior_learning=''):
    require_open()
    if not user.has_perm_code('applicant.apply'):
        raise PermissionDenied()
    if not programme.accepting_applications():
        raise ValidationError({'programme': 'This programme is not currently accepting applications.'})
    _check_choices(programme, track, cohort, mode, arrangement)
    for _ in range(5):
        try:
            with transaction.atomic():
                application = Application.objects.create(
                    reference=new_reference(), applicant=user, programme=programme, track=track, preferred_cohort=cohort,
                    delivery_mode=mode, teaching_arrangement=arrangement, motivation=motivation, prior_learning=prior_learning)
                log(application, 'draft_created', user, 'Draft started')
            return application
        except IntegrityError as exc:
            if 'one_active_application_per_programme' in str(exc):
                raise ValidationError({'programme': 'You already have an application in progress for this programme.'})
            continue  # reference collision: try another
    raise ValidationError({'detail': 'Could not create the application. Please try again.'})


@transaction.atomic
def update_draft(application, user, data):
    application = lock(application)
    if application.status != Application.DRAFT:
        raise ValidationError({'detail': 'Only a draft can be edited.'})
    merged = {k: data.get(k, getattr(application, k)) for k in ('track', 'preferred_cohort', 'delivery_mode', 'teaching_arrangement')}
    _check_choices(application.programme, merged['track'], merged['preferred_cohort'], merged['delivery_mode'], merged['teaching_arrangement'])
    for key, value in data.items():
        setattr(application, key, value)
    application.save()
    return application


def profile_problems(user):
    profile = getattr(user, 'applicant_profile', None)
    problems = []
    if not user.full_name.strip():
        problems.append('Add your full name.')
    if not user.phone.strip():
        problems.append('Add a phone number.')
    if profile is None or not profile.country.strip():
        problems.append('Add your country.')
    if profile is not None and profile.is_minor:
        if not (profile.guardian_name.strip() and profile.guardian_relationship.strip()
                and (profile.guardian_phone.strip() or profile.guardian_email.strip())):
            problems.append('Guardian name, relationship and a contact are required for applicants under 18.')
    return problems


@transaction.atomic
def submit(application, user):
    require_open()
    application = lock(application)
    if application.status != Application.DRAFT:
        raise ValidationError({'detail': 'This application has already been submitted.'})
    problems = profile_problems(user)
    if problems:
        raise ValidationError({'detail': 'Complete your profile before submitting.', 'problems': problems})
    if not application.programme.accepting_applications():
        raise ValidationError({'detail': 'This programme is no longer accepting applications.'})
    application.submitted_at = timezone.now()
    application.save(update_fields=['submitted_at'])
    move(application, Application.SUBMITTED, user, 'submitted', 'Application submitted')
    notify(application, 'We received your application', 'Thank you. Our admissions team will review your application.')
    return application


@transaction.atomic
def withdraw(application, user):
    application = lock(application)
    move(application, Application.WITHDRAWN, user, 'withdrawn', 'Withdrawn by applicant')
    return application


@transaction.atomic
def respond_to_information_request(application, user, response):
    application = lock(application)
    if application.status != Application.INFO_REQUESTED:
        raise ValidationError({'detail': 'No information has been requested.'})
    req = application.information_requests.select_for_update().filter(responded_at__isnull=True).first()
    if req is None:
        raise ValidationError({'detail': 'No information has been requested.'})
    req.response, req.responded_at = response.strip(), timezone.now()
    req.save(update_fields=['response', 'responded_at'])
    move(application, Application.UNDER_REVIEW, user, 'information_provided', 'Applicant provided the requested information')
    return application


# ---- Staff -----------------------------------------------------------------------------------

def _need(actor, code):
    if not actor.has_perm_code(code):
        raise PermissionDenied()


@transaction.atomic
def start_review(application, actor):
    _need(actor, 'admissions.review')
    application = lock(application)
    move(application, Application.UNDER_REVIEW, actor, 'review_started', 'Review started')
    return application


@transaction.atomic
def request_information(application, actor, message):
    _need(actor, 'admissions.review')
    application = lock(application)
    InformationRequest.objects.create(application=application, requested_by=actor, message=message.strip())
    move(application, Application.INFO_REQUESTED, actor, 'information_requested', message.strip())
    notify(application, 'More information needed for your application', 'Our admissions team needs a little more information. Please sign in to respond.')
    return application


@transaction.atomic
def record_placement(application, actor, level, notes, require_decision=False):
    _need(actor, 'admissions.review')
    application = lock(application)
    if level is not None and level.programme_id != application.programme_id:
        raise ValidationError({'recommended_level': 'This level belongs to a different programme.'})
    if application.status == Application.UNDER_REVIEW:
        move(application, Application.PLACEMENT_PENDING, actor, 'placement_started', 'Placement assessment in progress')
    elif application.status != Application.PLACEMENT_PENDING:
        raise ValidationError({'detail': 'Placement can only be recorded while an application is under review.'})
    PlacementAssessment.objects.create(application=application, assessor=actor, recommended_level=level, outcome_notes=notes)
    if level is not None:
        application.assigned_level = level
        application.save(update_fields=['assigned_level'])
    log(application, 'placement_recorded', actor, notes or 'Placement recorded', visible=False)
    return application


@transaction.atomic
def add_note(application, actor, body):
    _need(actor, 'admissions.notes')
    note = StaffNote.objects.create(application=application, author=actor, body=body.strip())
    log(application, 'note_added', actor, 'Staff note added', visible=False)
    return note


def _finance():
    from finance import services as finance_services   # imported lazily: finance depends on admissions
    return finance_services


@transaction.atomic
def approve(application, actor, cohort=None, level=None, reason=''):
    _need(actor, 'admissions.decide')
    application = lock(application)
    cohort = cohort or application.assigned_cohort or application.preferred_cohort
    if cohort is None:
        raise ValidationError({'cohort': 'Assign a cohort before approving.'})
    if cohort.programme_id != application.programme_id or not cohort.is_open_for_admission:
        raise ValidationError({'cohort': 'This cohort is not open for admission for this programme.'})
    if application.track_id and cohort.track_id not in (None, application.track_id):
        raise ValidationError({'cohort': 'This cohort is for a different track.'})
    level = level or application.assigned_level
    if level is not None and level.programme_id != application.programme_id:
        raise ValidationError({'level': 'This level belongs to a different programme.'})
    _assert_capacity(cohort)
    application.assigned_cohort, application.assigned_level = cohort, level
    application.decided_at, application.decision_reason = timezone.now(), reason[:500]
    application.save(update_fields=['assigned_cohort', 'assigned_level', 'decided_at', 'decision_reason'])
    move(application, Application.APPROVED, actor, 'approved', reason or 'Application approved')
    invoice = _finance().invoice_for_approval(application, actor)
    if invoice is None:
        confirm_enrolment(application, actor, basis='no_fee')
    else:
        notify(application, 'Your application was approved', 'Congratulations. Please sign in to complete payment and confirm your place.')
    application.refresh_from_db()
    return application


@transaction.atomic
def reject(application, actor, reason):
    _need(actor, 'admissions.decide')
    application = lock(application)
    application.decided_at, application.decision_reason = timezone.now(), reason.strip()[:500]
    application.save(update_fields=['decided_at', 'decision_reason'])
    move(application, Application.REJECTED, actor, 'rejected', reason.strip())
    notify(application, 'Update on your application', 'We have reviewed your application. Please sign in to see the outcome.')
    return application


def _assert_capacity(cohort):
    if cohort.capacity is not None:
        taken = Enrolment.objects.filter(cohort=cohort, status__in=Enrolment.LIVE).count()
        if taken >= cohort.capacity:
            raise ValidationError({'cohort': 'This cohort is full.'})


@transaction.atomic
def confirm_enrolment(application, actor=None, basis='payment'):
    """Create the enrolment for an approved, financially cleared application.

    Idempotent (webhook retries and double clicks return the existing enrolment) and race-safe:
    the application and cohort rows are locked and database constraints back them up.
    """
    application = lock(application)
    existing = Enrolment.objects.filter(application=application).first()
    if existing is not None:
        return existing
    if application.status != Application.APPROVED:
        raise ValidationError({'detail': 'Only an approved application can be enrolled.'})
    if _finance().amount_outstanding(application) > 0 and basis != 'payment':
        raise ValidationError({'detail': 'Required payment has not been completed.'})
    cohort = Cohort.objects.select_for_update().get(pk=application.assigned_cohort_id)
    _assert_capacity(cohort)
    try:
        with transaction.atomic():
            enrolment = Enrolment.objects.create(
                application=application, student=application.applicant, programme=application.programme, track=application.track,
                cohort=cohort, level=application.assigned_level, delivery_mode=application.delivery_mode,
                teaching_arrangement=application.teaching_arrangement, confirmed_by=actor, confirmation_basis=basis)
    except IntegrityError:
        raise ValidationError({'detail': 'This student is already enrolled in this programme or cohort.'})
    student_role = Role.objects.get(slug='student')
    UserRole.objects.get_or_create(user=application.applicant, role=student_role, defaults={'granted_by': actor})
    move(application, Application.ENROLLED, actor, 'enrolled', f'Enrolment confirmed ({basis})')
    notify(application, 'Your enrolment is confirmed', 'Your place is confirmed. You can now sign in to your student portal.')
    return enrolment


def enrol_manually(application, actor):
    _need(actor, 'admissions.enrol')
    return confirm_enrolment(application, actor, basis='staff')
