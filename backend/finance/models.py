from django.conf import settings
from django.db import models
from django.db.models import F, Q

User = settings.AUTH_USER_MODEL


class FeeItem(models.Model):
    """Configurable fee record. No amounts are built in: finance staff enter approved figures."""
    REGISTRATION, TUITION = 'registration', 'tuition'
    ONE_OFF, MONTHLY, SEMESTER = 'one_off', 'monthly', 'semester'
    programme = models.ForeignKey('academics.Programme', on_delete=models.PROTECT, related_name='fee_items')
    track = models.ForeignKey('academics.Track', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    cohort = models.ForeignKey('academics.Cohort', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    teaching_arrangement = models.ForeignKey('academics.TeachingArrangement', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    fee_type = models.CharField(max_length=20, choices=[(REGISTRATION, 'Registration'), (TUITION, 'Tuition')])
    name = models.CharField(max_length=150)
    amount_minor = models.PositiveBigIntegerField(help_text='Smallest currency unit (kobo).')
    currency = models.CharField(max_length=3, default='NGN')
    billing_period = models.CharField(max_length=10, choices=[(ONE_OFF, 'One-off'), (MONTHLY, 'Monthly'), (SEMESTER, 'Per semester')], default=ONE_OFF)
    is_active = models.BooleanField(default=True)
    is_public = models.BooleanField(default=False, help_text='Show on the public programme information.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['programme', 'fee_type', 'name']
        constraints = [models.CheckConstraint(condition=Q(amount_minor__gt=0), name='fee_amount_positive')]


class Invoice(models.Model):
    ISSUED, PARTIAL, PAID, VOID = 'issued', 'partially_paid', 'paid', 'void'
    number = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='invoices')
    application = models.ForeignKey('admissions.Application', null=True, blank=True, on_delete=models.PROTECT, related_name='invoices')
    kind = models.CharField(max_length=20, default='tuition')
    status = models.CharField(max_length=15, choices=[(ISSUED, 'Issued'), (PARTIAL, 'Partially paid'), (PAID, 'Paid'), (VOID, 'Void')], default=ISSUED, db_index=True)
    currency = models.CharField(max_length=3, default='NGN')
    subtotal_minor = models.BigIntegerField(default=0)
    discount_minor = models.BigIntegerField(default=0)
    total_minor = models.BigIntegerField(default=0)
    paid_minor = models.BigIntegerField(default=0)
    refunded_minor = models.BigIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    issued_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(condition=Q(total_minor__gte=0) & Q(paid_minor__gte=0) & Q(refunded_minor__gte=0) & Q(refunded_minor__lte=F('paid_minor')), name='invoice_amounts_sane'),
            models.UniqueConstraint(fields=['application', 'kind'], condition=~Q(status='void') & Q(application__isnull=False), name='one_live_invoice_per_application_kind'),
        ]

    @property
    def outstanding_minor(self):
        if self.status == self.VOID:
            return 0
        return max(self.total_minor - (self.paid_minor - self.refunded_minor), 0)


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='lines')
    description = models.CharField(max_length=200)
    amount_minor = models.PositiveBigIntegerField()
    fee_item = models.ForeignKey(FeeItem, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')


class Adjustment(models.Model):
    SCHOLARSHIP, DISCOUNT = 'scholarship', 'discount'
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='adjustments')
    kind = models.CharField(max_length=12, choices=[(SCHOLARSHIP, 'Scholarship'), (DISCOUNT, 'Discount')])
    amount_minor = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=300)
    approved_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount_minor__gt=0), name='adjustment_positive')]


class Payment(models.Model):
    INITIATED, SUCCESS, FAILED, ABANDONED, FLAGGED = 'initiated', 'success', 'failed', 'abandoned', 'flagged'
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='payments')
    reference = models.CharField(max_length=40, unique=True)
    provider = models.CharField(max_length=12, choices=[('paystack', 'Paystack'), ('manual', 'Manual')])
    method = models.CharField(max_length=40, blank=True)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default='NGN')
    status = models.CharField(max_length=10, choices=[(INITIATED, 'Initiated'), (SUCCESS, 'Success'), (FAILED, 'Failed'), (ABANDONED, 'Abandoned'), (FLAGGED, 'Flagged for review')], default=INITIATED, db_index=True)
    applied = models.BooleanField(default=False, help_text='Counted towards the invoice balance.')
    provider_transaction_id = models.CharField(max_length=64, blank=True)
    receipt_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    sponsor_name = models.CharField(max_length=150, blank=True)
    note = models.CharField(max_length=300, blank=True)
    reconciliation_note = models.CharField(max_length=300, blank=True)
    recorded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(condition=Q(amount_minor__gt=0), name='payment_amount_positive'),
            models.CheckConstraint(condition=Q(applied=False) | Q(status='success'), name='only_successful_payments_apply'),
        ]


class Refund(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='refunds')
    amount_minor = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=300)
    recorded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount_minor__gt=0), name='refund_positive')]


class PaystackEvent(models.Model):
    """One row per distinct webhook body: the idempotency key that makes retries harmless."""
    body_sha256 = models.CharField(max_length=64, unique=True)
    event = models.CharField(max_length=60, blank=True)
    reference = models.CharField(max_length=64, blank=True)
    outcome = models.CharField(max_length=60, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)


class FinanceAuditLog(models.Model):
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    action = models.CharField(max_length=60, db_index=True)
    object_type = models.CharField(max_length=40, blank=True)
    object_ref = models.CharField(max_length=64, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError('Finance audit entries are append-only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('Finance audit entries are append-only')
