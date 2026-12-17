from django.db import transaction
from rest_framework import serializers

from . import models as m


def _str_list(value, max_items=40, max_len=300):
    if not isinstance(value, list) or len(value) > max_items or not all(isinstance(v, str) and 0 < len(v.strip()) <= max_len for v in value):
        raise serializers.ValidationError(f'Provide a list of up to {max_items} non-empty strings (max {max_len} characters each).')
    return [v.strip() for v in value]


def make_serializer(model):
    meta = type('Meta', (), {'model': model, 'fields': '__all__'})
    return type(f'{model.__name__}Serializer', (serializers.ModelSerializer,), {'Meta': meta})


DeliveryModeSerializer = make_serializer(m.DeliveryMode)
TeachingArrangementSerializer = make_serializer(m.TeachingArrangement)
SubjectSerializer = make_serializer(m.Subject)
TrackSerializer = make_serializer(m.Track)
CalendarEventSerializer = make_serializer(m.CalendarEvent)
TimetableSlotSerializer = make_serializer(m.TimetableSlot)


class ProgrammeSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Programme
        fields = '__all__'
        read_only_fields = ['status', 'published_at', 'archived_at', 'created_at', 'updated_at']

    def validate_learning_objectives(self, value):
        return _str_list(value)

    def validate_curriculum_topics(self, value):
        return _str_list(value, max_len=200)


class LevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Level
        fields = '__all__'

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))
        programme, track, nxt = get('programme'), get('track'), get('next_level')
        if track and track.programme_id != programme.pk:
            raise serializers.ValidationError({'track': 'This track belongs to a different programme.'})
        if nxt:
            if nxt.programme_id != programme.pk:
                raise serializers.ValidationError({'next_level': 'The next level must belong to the same programme.'})
            seen, cursor = set(), nxt
            while cursor is not None:  # progression must not loop back
                if (self.instance and cursor.pk == self.instance.pk) or cursor.pk in seen:
                    raise serializers.ValidationError({'next_level': 'This would create a progression loop.'})
                seen.add(cursor.pk)
                cursor = cursor.next_level
        return attrs


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Course
        fields = '__all__'

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))
        programme, track, level = get('programme'), get('track'), get('level')
        if track and track.programme_id != programme.pk:
            raise serializers.ValidationError({'track': 'This track belongs to a different programme.'})
        if level:
            if level.programme_id != programme.pk:
                raise serializers.ValidationError({'level': 'This level belongs to a different programme.'})
            if track and level.track_id not in (None, track.pk):
                raise serializers.ValidationError({'level': 'This level belongs to a different track.'})
        return attrs


class CurriculumUnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.CurriculumUnit
        fields = '__all__'

    def validate_objectives(self, value):
        return _str_list(value)

    def validate(self, attrs):
        parent = attrs.get('parent', getattr(self.instance, 'parent', None))
        course = attrs.get('course', getattr(self.instance, 'course', None))
        if parent and parent.course_id != course.pk:
            raise serializers.ValidationError({'parent': 'The parent unit must belong to the same course.'})
        return attrs


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Lesson
        fields = '__all__'

    def validate_objectives(self, value):
        return _str_list(value)


class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.AcademicYear
        fields = '__all__'
        # The partial unique constraint is enforced by switching the old year off in create/update below.
        extra_kwargs = {'is_current': {'validators': []}}

    def create(self, data):
        with transaction.atomic():
            if data.get('is_current'):
                m.AcademicYear.objects.update(is_current=False)
            return super().create(data)

    def update(self, instance, data):
        with transaction.atomic():
            if data.get('is_current'):
                m.AcademicYear.objects.exclude(pk=instance.pk).update(is_current=False)
            return super().update(instance, data)


class SemesterSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Semester
        fields = '__all__'

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))
        year, start, end = get('year'), get('starts_on'), get('ends_on')
        if start >= end:
            raise serializers.ValidationError({'ends_on': 'The semester must end after it starts.'})
        if start < year.starts_on or end > year.ends_on:
            raise serializers.ValidationError('The semester must fall within its academic year.')
        siblings = m.Semester.objects.filter(year=year).exclude(pk=getattr(self.instance, 'pk', None))
        if siblings.filter(starts_on__lt=end, ends_on__gt=start).exists():
            raise serializers.ValidationError('This semester overlaps another semester in the same year.')
        return attrs


class CohortSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Cohort
        fields = '__all__'

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))
        programme, track = get('programme'), get('track')
        if track and track.programme_id != programme.pk:
            raise serializers.ValidationError({'track': 'This track belongs to a different programme.'})
        mode, arrangement = get('delivery_mode'), get('teaching_arrangement')
        if programme.delivery_modes.exists() and not programme.delivery_modes.filter(pk=mode.pk).exists():
            raise serializers.ValidationError({'delivery_mode': 'This programme is not offered in that delivery mode.'})
        if programme.teaching_arrangements.exists() and not programme.teaching_arrangements.filter(pk=arrangement.pk).exists():
            raise serializers.ValidationError({'teaching_arrangement': 'This programme is not offered with that teaching arrangement.'})
        return attrs


class ClassGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.ClassGroup
        fields = '__all__'

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))
        cohort, course = get('cohort'), get('course')
        if course and course.programme_id != cohort.programme_id:
            raise serializers.ValidationError({'course': 'This course belongs to a different programme than the cohort.'})
        return attrs


class InstructorAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.InstructorAssignment
        fields = '__all__'

    def validate_instructor(self, user):
        if not user.is_active or 'instructor' not in user.role_slugs():
            raise serializers.ValidationError('Only active users with the instructor role can be assigned to teach.')
        return user
