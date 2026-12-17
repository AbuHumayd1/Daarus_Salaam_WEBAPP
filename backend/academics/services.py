from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Programme, ProgrammeRevision

SNAPSHOT_FIELDS = ['slug', 'name', 'tagline', 'pathway', 'summary', 'description', 'learning_objectives', 'curriculum_topics',
                   'entry_requirements', 'duration_text', 'duration_weeks', 'intro_video_url', 'video_thumbnail_url',
                   'video_captions_url', 'syllabus_url', 'admissions_open', 'status']


def snapshot(programme):
    data = {f: getattr(programme, f) for f in SNAPSHOT_FIELDS}
    data['admissions_opens_at'] = programme.admissions_opens_at.isoformat() if programme.admissions_opens_at else None
    data['admissions_closes_at'] = programme.admissions_closes_at.isoformat() if programme.admissions_closes_at else None
    data['delivery_modes'] = sorted(programme.delivery_modes.values_list('slug', flat=True))
    data['teaching_arrangements'] = sorted(programme.teaching_arrangements.values_list('slug', flat=True))
    data['tracks'] = list(programme.tracks.values('slug', 'name', 'is_active'))
    data['levels'] = list(programme.levels.values('code', 'name', 'sequence', 'track__slug', 'is_active'))
    data['courses'] = [{'code': c.code, 'name': c.name, 'is_active': c.is_active,
                        'units': list(c.units.values_list('title', flat=True))} for c in programme.courses.prefetch_related('units')]
    return data


def record_revision(programme, actor, note=''):
    """Append an immutable snapshot of the programme and its curriculum."""
    with transaction.atomic():
        locked = Programme.objects.select_for_update().get(pk=programme.pk)
        last = locked.revisions.aggregate(m=Max('number'))['m'] or 0
        return ProgrammeRevision.objects.create(programme=locked, number=last + 1, snapshot=snapshot(locked),
                                                note=note[:300], changed_by=actor)


def readiness_problems(programme):
    problems = []
    if not programme.name.strip():
        problems.append('A name is required.')
    if not programme.summary.strip():
        problems.append('A summary is required.')
    if not programme.description.strip():
        problems.append('A description is required.')
    if not programme.delivery_modes.exists():
        problems.append('At least one delivery mode is required.')
    if not programme.teaching_arrangements.exists():
        problems.append('At least one teaching arrangement is required.')
    return problems


@transaction.atomic
def publish(programme, actor):
    programme = Programme.objects.select_for_update().get(pk=programme.pk)
    if programme.status == Programme.ARCHIVED:
        raise ValidationError({'detail': 'Restore an archived programme before publishing it.'})
    problems = readiness_problems(programme)
    if problems:
        raise ValidationError({'detail': 'This programme is not ready to publish.', 'problems': problems})
    if programme.status != Programme.PUBLISHED:
        programme.status = Programme.PUBLISHED
        programme.published_at = timezone.now()
        programme.save(update_fields=['status', 'published_at', 'updated_at'])
        record_revision(programme, actor, 'Published')
    return programme


@transaction.atomic
def unpublish(programme, actor):
    programme = Programme.objects.select_for_update().get(pk=programme.pk)
    if programme.status == Programme.PUBLISHED:
        programme.status = Programme.DRAFT
        programme.save(update_fields=['status', 'updated_at'])
        record_revision(programme, actor, 'Unpublished')
    return programme


@transaction.atomic
def archive(programme, actor):
    programme = Programme.objects.select_for_update().get(pk=programme.pk)
    if programme.status != Programme.ARCHIVED:
        programme.status = Programme.ARCHIVED
        programme.archived_at = timezone.now()
        programme.admissions_open = False
        programme.save(update_fields=['status', 'archived_at', 'admissions_open', 'updated_at'])
        record_revision(programme, actor, 'Archived')
    return programme


@transaction.atomic
def restore(programme, actor):
    programme = Programme.objects.select_for_update().get(pk=programme.pk)
    if programme.status == Programme.ARCHIVED:
        programme.status = Programme.DRAFT
        programme.archived_at = None
        programme.save(update_fields=['status', 'archived_at', 'updated_at'])
        record_revision(programme, actor, 'Restored to draft')
    return programme
