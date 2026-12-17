from django.core.management.base import BaseCommand
from django.db import transaction

from academics import services
from academics.models import DeliveryMode, Level, Programme, TeachingArrangement, Track

STAGES = [('ibtidaiyyah', 'Ibtidā’iyyah'), ('idadiyyah', 'Iʿdādiyyah'), ('thanawiyyah', 'Thānawiyyah')]

PROGRAMMES = [
    dict(slug='beginner-arabic', name='Beginner Arabic', tagline='For true beginners', pathway='Foundational Arabic Pathway',
         summary='Build foundational vocabulary, reading fluency and correct pronunciation.',
         description='A programme for complete beginners covering foundational vocabulary, reading fluency, correct pronunciation and foundational Arabic comprehension. Taught live only.',
         topics=['Foundational vocabulary', 'Reading fluency', 'Pronunciation'], modes=['live'], arrangements=['group', 'private'], sort=10),
    dict(slug='arabic', name='Arabic Programme', tagline='Formal track', pathway='Ibtidā’iyyah → Iʿdādiyyah → Thānawiyyah',
         summary='Study Nahwu, Sarf and Balaghah through a structured academic pathway.',
         description='Nahwu, Sarf and Balaghah with vocabulary development and linguistic analysis, following the traditional academic stages.',
         topics=['Nahwu', 'Sarf', 'Balaghah'], modes=['live', 'recorded'], arrangements=['group', 'private'], stages=True, sort=20),
    dict(slug='quran', name='Qur’an Memorization & Revision', tagline='All levels', pathway='Hifz, Itqan & Muraja’ah',
         summary='Structured memorization, Tajweed and revision with individual guidance.',
         description='Hifz, Tajweed, Itqan and Muraja’ah with individual memorization and revision targets and teacher-guided progression.',
         topics=['Memorization', 'Tajweed', 'Revision'], modes=['live', 'recorded'], arrangements=['group', 'private'], sort=30),
    dict(slug='islamic-studies', name='Islamic Studies', tagline='Islamic sciences', pathway='Foundational studies and classical Arabic texts',
         summary='Study Aqeedah, Fiqh, Tafseer, Hadith and Seerah.',
         description='Aqeedah, Fiqh, Hadith, Tafseer and Seerah, with basic Arabic where applicable. The classical texts track follows the traditional academic stages.',
         topics=['Aqeedah', 'Fiqh', 'Tafseer', 'Hadith', 'Seerah'], modes=['live', 'recorded'], arrangements=['group', 'private'],
         tracks=[('foundational', 'Foundational Islamic studies', False), ('classical-texts', 'Classical Arabic texts', True)], sort=40),
]


class Command(BaseCommand):
    help = ('Create the institute\'s four programmes as UNPUBLISHED drafts from the existing public-site wording. '
            'Idempotent. Nothing is published, no fees, durations or dates are invented; the owner reviews and publishes.')

    @transaction.atomic
    def handle(self, *args, **opts):
        modes = {m.slug: m for m in DeliveryMode.objects.all()}
        arrangements = {a.slug: a for a in TeachingArrangement.objects.all()}
        for spec in PROGRAMMES:
            programme, created = Programme.objects.get_or_create(slug=spec['slug'], defaults=dict(
                name=spec['name'], tagline=spec['tagline'], pathway=spec['pathway'], summary=spec['summary'],
                description=spec['description'], curriculum_topics=spec['topics'], sort_order=spec['sort']))
            if not created:
                continue
            programme.delivery_modes.set([modes[s] for s in spec['modes']])
            programme.teaching_arrangements.set([arrangements[s] for s in spec['arrangements']])
            if spec.get('stages'):
                self._stages(programme, None)
            for slug, name, staged in spec.get('tracks', []):
                track = Track.objects.create(programme=programme, slug=slug, name=name)
                if staged:
                    self._stages(programme, track)
            services.record_revision(programme, None, 'Created from existing public-site content (draft)')
            self.stdout.write(f'Created draft: {programme.name}')

    def _stages(self, programme, track):
        levels = [Level.objects.create(programme=programme, track=track, code=code, name=name, sequence=i + 1)
                  for i, (code, name) in enumerate(STAGES)]
        for current, nxt in zip(levels, levels[1:]):
            current.next_level = nxt
            current.save(update_fields=['next_level'])
