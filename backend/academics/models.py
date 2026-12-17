from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, URLValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

_https_validator = URLValidator(schemes=['https'])


def https_only(value):
    """Resource links must be HTTPS. (A plain function: DRF drops URLValidator instances from model fields.)"""
    _https_validator(value)


class DeliveryMode(models.Model):
    """How teaching is delivered (live, recorded, ...). Admin-creatable; nothing depends on the slugs."""
    slug = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    is_live = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class TeachingArrangement(models.Model):
    """Group, private, or any arrangement the institute introduces later."""
    slug = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Subject(models.Model):
    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Programme(models.Model):
    DRAFT, PUBLISHED, ARCHIVED = 'draft', 'published', 'archived'
    STATUSES = [(DRAFT, 'Draft'), (PUBLISHED, 'Published'), (ARCHIVED, 'Archived')]

    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=150)
    tagline = models.CharField(max_length=200, blank=True, help_text='Short label shown on cards, e.g. "For true beginners".')
    pathway = models.CharField(max_length=250, blank=True, help_text='Pathway line, e.g. a progression of stages.')
    summary = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    learning_objectives = models.JSONField(default=list, blank=True)
    curriculum_topics = models.JSONField(default=list, blank=True, help_text='"What you will study" list for the public page.')
    entry_requirements = models.TextField(blank=True)
    duration_text = models.CharField(max_length=200, blank=True, help_text='Left blank until the institute confirms it.')
    duration_weeks = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    delivery_modes = models.ManyToManyField(DeliveryMode, blank=True, related_name='programmes')
    teaching_arrangements = models.ManyToManyField(TeachingArrangement, blank=True, related_name='programmes')
    intro_video_url = models.URLField(blank=True, validators=[https_only])
    video_thumbnail_url = models.URLField(blank=True, validators=[https_only])
    video_captions_url = models.URLField(blank=True, validators=[https_only])
    syllabus_url = models.URLField(blank=True, validators=[https_only])
    admissions_open = models.BooleanField(default=False)
    admissions_opens_at = models.DateTimeField(null=True, blank=True)
    admissions_closes_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=DRAFT, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name']
        constraints = [
            models.CheckConstraint(condition=Q(admissions_closes_at__isnull=True) | Q(admissions_opens_at__isnull=True)
                                   | Q(admissions_closes_at__gt=F('admissions_opens_at')), name='programme_admission_window_valid'),
        ]

    def __str__(self):
        return self.name

    @property
    def is_published(self):
        return self.status == self.PUBLISHED

    def accepting_applications(self, now=None):
        """True only while published, switched on, and inside the (optional) admission window."""
        now = now or timezone.now()
        if not (self.is_published and self.admissions_open):
            return False
        if self.admissions_opens_at and now < self.admissions_opens_at:
            return False
        if self.admissions_closes_at and now >= self.admissions_closes_at:
            return False
        return True


class ProgrammeRevision(models.Model):
    """Immutable snapshot taken whenever a programme or its curriculum changes."""
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name='revisions')
    number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    note = models.CharField(max_length=300, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-number']
        constraints = [models.UniqueConstraint(fields=['programme', 'number'], name='programme_revision_unique')]

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError('Programme revisions are immutable')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError('Programme revisions are immutable')


class Track(models.Model):
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name='tracks')
    slug = models.SlugField(max_length=60)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['sort_order', 'name']
        constraints = [models.UniqueConstraint(fields=['programme', 'slug'], name='track_slug_per_programme')]

    def __str__(self):
        return f'{self.programme.name} / {self.name}'


class Level(models.Model):
    """An academic stage or level, optionally scoped to a track (e.g. Ibtida'iyyah, I'dadiyyah, Thanawiyyah)."""
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name='levels')
    track = models.ForeignKey(Track, null=True, blank=True, on_delete=models.PROTECT, related_name='levels')
    code = models.SlugField(max_length=40)
    name = models.CharField(max_length=120)
    sequence = models.PositiveSmallIntegerField(default=1)
    next_level = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='previous_levels',
                                   help_text='Academic progression: the level a learner moves to next.')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['programme', 'track', 'sequence']
        constraints = [
            models.UniqueConstraint(fields=['programme', 'track', 'code'], name='level_code_unique', nulls_distinct=False),
            models.UniqueConstraint(fields=['programme', 'track', 'sequence'], name='level_sequence_unique', nulls_distinct=False),
            models.CheckConstraint(condition=~Q(next_level=F('id')), name='level_not_its_own_successor'),
        ]

    def __str__(self):
        return self.name


class AcademicYear(models.Model):
    name = models.CharField(max_length=40, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ['-starts_on']
        constraints = [
            models.CheckConstraint(condition=Q(ends_on__gt=F('starts_on')), name='academic_year_dates_valid'),
            models.UniqueConstraint(fields=['is_current'], condition=Q(is_current=True), name='single_current_academic_year'),
        ]

    def __str__(self):
        return self.name


class Semester(models.Model):
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='semesters')
    number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    name = models.CharField(max_length=80)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        ordering = ['year', 'number']
        constraints = [
            models.UniqueConstraint(fields=['year', 'number'], name='semester_number_per_year'),
            models.CheckConstraint(condition=Q(ends_on__gt=F('starts_on')), name='semester_dates_valid'),
        ]

    def __str__(self):
        return f'{self.year.name} / {self.name}'


class Cohort(models.Model):
    PLANNED, OPEN, CLOSED, RUNNING, COMPLETED, ARCHIVED = 'planned', 'open', 'closed', 'running', 'completed', 'archived'
    STATUSES = [(PLANNED, 'Planned'), (OPEN, 'Open for admission'), (CLOSED, 'Admission closed'),
                (RUNNING, 'Running'), (COMPLETED, 'Completed'), (ARCHIVED, 'Archived')]

    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name='cohorts')
    track = models.ForeignKey(Track, null=True, blank=True, on_delete=models.PROTECT, related_name='cohorts')
    semester = models.ForeignKey(Semester, null=True, blank=True, on_delete=models.PROTECT, related_name='cohorts')
    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=150)
    intake_number = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    delivery_mode = models.ForeignKey(DeliveryMode, on_delete=models.PROTECT, related_name='cohorts')
    teaching_arrangement = models.ForeignKey(TeachingArrangement, on_delete=models.PROTECT, related_name='cohorts')
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    status = models.CharField(max_length=10, choices=STATUSES, default=PLANNED, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-starts_on', 'code']
        constraints = [
            models.CheckConstraint(condition=Q(ends_on__isnull=True) | Q(starts_on__isnull=True) | Q(ends_on__gt=F('starts_on')), name='cohort_dates_valid'),
        ]

    def __str__(self):
        return self.name

    @property
    def is_open_for_admission(self):
        return self.status == self.OPEN and self.programme.is_published


class Course(models.Model):
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name='courses')
    track = models.ForeignKey(Track, null=True, blank=True, on_delete=models.PROTECT, related_name='courses')
    level = models.ForeignKey(Level, null=True, blank=True, on_delete=models.PROTECT, related_name='courses')
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.PROTECT, related_name='courses')
    code = models.SlugField(max_length=40)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['programme', 'code']
        constraints = [models.UniqueConstraint(fields=['programme', 'code'], name='course_code_per_programme')]

    def __str__(self):
        return self.name


class CurriculumUnit(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='units')
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='children')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    objectives = models.JSONField(default=list, blank=True)
    sequence = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['course', 'sequence']
        constraints = [models.CheckConstraint(condition=~Q(parent=F('id')), name='unit_not_its_own_parent')]

    def __str__(self):
        return self.title


class Lesson(models.Model):
    DRAFT, PUBLISHED = 'draft', 'published'
    unit = models.ForeignKey(CurriculumUnit, on_delete=models.PROTECT, related_name='lessons')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    objectives = models.JSONField(default=list, blank=True)
    sequence = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=[(DRAFT, 'Draft'), (PUBLISHED, 'Published')], default=DRAFT)

    class Meta:
        ordering = ['unit', 'sequence']
        constraints = [models.UniqueConstraint(fields=['unit', 'sequence'], name='lesson_sequence_per_unit')]


class ClassGroup(models.Model):
    cohort = models.ForeignKey(Cohort, on_delete=models.PROTECT, related_name='class_groups')
    course = models.ForeignKey(Course, null=True, blank=True, on_delete=models.PROTECT, related_name='class_groups')
    name = models.CharField(max_length=120)
    teaching_arrangement = models.ForeignKey(TeachingArrangement, on_delete=models.PROTECT, related_name='class_groups')
    capacity = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['cohort', 'name']
        constraints = [models.UniqueConstraint(fields=['cohort', 'name'], name='class_group_name_per_cohort')]

    def __str__(self):
        return f'{self.cohort.name} / {self.name}'


class InstructorAssignment(models.Model):
    LEAD, ASSISTANT = 'lead', 'assistant'
    instructor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='teaching_assignments')
    class_group = models.ForeignKey(ClassGroup, on_delete=models.PROTECT, related_name='instructor_assignments')
    role = models.CharField(max_length=10, choices=[(LEAD, 'Lead'), (ASSISTANT, 'Assistant')], default=LEAD)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['instructor', 'class_group'], name='one_assignment_per_instructor_group'),
            models.CheckConstraint(condition=Q(ends_on__isnull=True) | Q(starts_on__isnull=True) | Q(ends_on__gte=F('starts_on')), name='assignment_dates_valid'),
        ]

    def clean(self):
        if self.instructor_id and 'instructor' not in self.instructor.role_slugs():
            raise ValidationError('Only users with the instructor role can be assigned to teach.')


class TimetableSlot(models.Model):
    class_group = models.ForeignKey(ClassGroup, on_delete=models.CASCADE, related_name='timetable_slots')
    weekday = models.PositiveSmallIntegerField(choices=[(i, d) for i, d in enumerate(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'])])
    starts_at = models.TimeField()
    ends_at = models.TimeField()
    timezone_name = models.CharField(max_length=64, default='Africa/Lagos')
    effective_from = models.DateField(null=True, blank=True)
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['class_group', 'weekday', 'starts_at']
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='timetable_times_valid'),
            models.CheckConstraint(condition=Q(weekday__lte=6), name='timetable_weekday_valid'),
        ]


class CalendarEvent(models.Model):
    year = models.ForeignKey(AcademicYear, null=True, blank=True, on_delete=models.PROTECT, related_name='events')
    semester = models.ForeignKey(Semester, null=True, blank=True, on_delete=models.PROTECT, related_name='events')
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=40, blank=True)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    is_public = models.BooleanField(default=False)

    class Meta:
        ordering = ['starts_on', 'title']
        constraints = [models.CheckConstraint(condition=Q(ends_on__isnull=True) | Q(ends_on__gte=F('starts_on')), name='calendar_event_dates_valid')]
