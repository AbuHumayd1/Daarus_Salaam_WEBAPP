from django.db import migrations

MODES = [('live', 'Live', True), ('recorded', 'Recorded', False)]
ARRANGEMENTS = [('group', 'Group'), ('private', 'Private')]


def seed(apps, schema_editor):
    DeliveryMode = apps.get_model('academics', 'DeliveryMode')
    TeachingArrangement = apps.get_model('academics', 'TeachingArrangement')
    for slug, name, is_live in MODES:
        DeliveryMode.objects.get_or_create(slug=slug, defaults={'name': name, 'is_live': is_live})
    for slug, name in ARRANGEMENTS:
        TeachingArrangement.objects.get_or_create(slug=slug, defaults={'name': name})


class Migration(migrations.Migration):
    dependencies = [('academics', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
