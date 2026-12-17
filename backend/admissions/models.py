from django.conf import settings
from django.db import models
from django.db.models import Q

User = settings.AUTH_USER_MODEL


class ApplicantProfile(models.Model):
    """Deliberately minimal: no date of birth, ID numbers or documents are collected."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='applicant_profile')
    country = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, blank=True)
    is_minor = models.BooleanField(default=False, help_text='Applicant is under 18; guardian details are then required.')
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_relationship = models.CharField(max_length=60, blank=True)
    guardian_phone = models.CharField(max_length=32, blank=True)
    guardian_email = models.EmailField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class Application(models.Model):
    DRAFT, SUBMITTED, UNDER_REVIEW, INFO_REQUESTED = 'draft', 'submitted', 'under_review', 'info_requested'
    PLACEMENT_PENDING, APPROVED, REJECTED, WITHDRAWN, ENROLLED = 'placement_pending', 'approved', 'rejected', 'withdrawn', 'enrolled'
    STATUSES = [(s, s.replace('_', ' ').title()) for s in
                (DRAFT, SUBMITTED, UNDER_REVIEW, INFO_REQUESTED, PLACEMENT_PENDING, APPROVED, REJECTED, WITHDRAWN, ENROLLED)]
    ACTIVE = (DRAFT, SUBMITTED, UNDER_REVIEW, INFO_REQUESTED, PLACEMENT_PENDING, APPROVED)
    TRANSITIONS = {
        DRAFT: {SUBMITTED, WITHDRAWN},
        SUBMITTED: {UNDER_REVIEW, WITHDRAWN},
        UNDER_REVIEW: {INFO_REQUESTED, PLACEMENT_PENDING, APPROVED, REJECTED, WITHDRAWN},
        INFO_REQUESTED: {UNDER_REVIEW, WITHDRAWN},
        PLACEMENT_PENDING: {UNDER_REVIEW, APPROVED, REJECTED, WITHDRAWN},
        APPROVED: {ENROLLED, WITHDRAWN},
        REJECTED: set(), WITHDRAWN: set(), ENROLLED: set(),
    }

    reference = models.CharField(max_length=16, unique=True, editable=False)
    applicant = models.ForeignKey(User, on_delete=models.PROTECT, related_name='applications')
    programme = models.ForeignKey('academics.Programme', on_delete=models.PROTECT, related_name='applications')
    track = models.ForeignKey('academics.Track', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    preferred_cohort = models.ForeignKey('academics.Cohort', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    delivery_mode = models.ForeignKey('academics.DeliveryMode', on_delete=models.PROTECT, related_name='+')
    teaching_arrangement = models.ForeignKey('academics.TeachingArrangement', on_delete=models.PROTECT, related_name='+')
    motivation = models.TextField(blank=True, max_length=2000)
    prior_learning = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=20, choices=STATUSES, default=DRAFT, db_index=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.CharField(max_length=500, blank=True, help_text='Shown to the applicant.')
    assigned_cohort = models.ForeignKey('academics.Cohort', null=True, blank=True, on_delete=models.PROTECT, related_name='assigned_applications')
    assigned_level = models.ForeignKey('academics.Level', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            # One live application per applicant and programme: duplicates are impossible, not merely discouraged.
            models.UniqueConstraint(fields=['applicant', 'programme'], condition=Q(status__in=('draft', 'submitted', 'under_review', 'info_requested', 'placement_pending', 'approved')),
                                    name='one_active_application_per_programme'),
        ]

    def __str__(self):
        return self.reference

    def can_move_to(self, new_status):
        return new_status in self.TRANSITIONS[self.status]


class ApplicationEvent(models.Model):
    """Append-only history of everything that happened to an application."""
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name='events')
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20, blank=True)
    kind = models.CharField(max_length=40)
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    message = models.CharField(max_length=500, blank=True)
    visible_to_applicant = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError('Application history is append-only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('Application history is append-only')


class StaffNote(models.Model):
    """Internal notes. Never returned by any applicant-facing endpoint."""
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name='notes')
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']


class InformationRequest(models.Model):
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name='information_requests')
    requested_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    message = models.CharField(max_length=1000)
    response = models.CharField(max_length=2000, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['requested_at']
        constraints = [models.UniqueConstraint(fields=['application'], condition=Q(responded_at__isnull=True), name='one_open_information_request')]


class PlacementAssessment(models.Model):
    """Manual placement outcome recorded by staff (automated assessment arrives with the examination engine)."""
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name='placements')
    assessor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    recommended_level = models.ForeignKey('academics.Level', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    outcome_notes = models.CharField(max_length=1000, blank=True)
    assessed_at = models.DateTimeField(auto_now_add=True)


class Enrolment(models.Model):
    ACTIVE, SUSPENDED, COMPLETED, WITHDRAWN = 'active', 'suspended', 'completed', 'withdrawn'
    STATUSES = [(ACTIVE, 'Active'), (SUSPENDED, 'Suspended'), (COMPLETED, 'Completed'), (WITHDRAWN, 'Withdrawn')]
    LIVE = (ACTIVE, SUSPENDED)

    application = models.OneToOneField(Application, on_delete=models.PROTECT, related_name='enrolment')
    student = models.ForeignKey(User, on_delete=models.PROTECT, related_name='enrolments')
    programme = models.ForeignKey('academics.Programme', on_delete=models.PROTECT, related_name='enrolments')
    track = models.ForeignKey('academics.Track', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    cohort = models.ForeignKey('academics.Cohort', on_delete=models.PROTECT, related_name='enrolments')
    level = models.ForeignKey('academics.Level', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    delivery_mode = models.ForeignKey('academics.DeliveryMode', on_delete=models.PROTECT, related_name='+')
    teaching_arrangement = models.ForeignKey('academics.TeachingArrangement', on_delete=models.PROTECT, related_name='+')
    status = models.CharField(max_length=10, choices=STATUSES, default=ACTIVE)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    confirmed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    confirmation_basis = models.CharField(max_length=20, help_text='payment, no_fee or staff')

    class Meta:
        ordering = ['-enrolled_at']
        constraints = [
            models.UniqueConstraint(fields=['student', 'programme'], condition=Q(status__in=('active', 'suspended')), name='one_live_enrolment_per_programme'),
            models.UniqueConstraint(fields=['student', 'cohort'], condition=Q(status__in=('active', 'suspended')), name='one_live_enrolment_per_cohort'),
        ]
