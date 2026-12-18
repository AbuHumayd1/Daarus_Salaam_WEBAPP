from django.db import transaction

from .models import Permission, Role
from .registry import PERMISSIONS, ROLES


@transaction.atomic
def sync_registry(reset_system_roles=False):
    """Upsert permissions and system roles.

    Existing roles keep the permissions an administrator gave them (so local customisation is not
    overwritten on every migrate). The exception is system_admin, which always holds every permission,
    and reset_system_roles=True which restores registry defaults.
    """
    perms = {}
    for code, description in PERMISSIONS.items():
        perm, _ = Permission.objects.update_or_create(codename=code, defaults={'description': description})
        perms[code] = perm
    for slug, spec in ROLES.items():
        role, created = Role.objects.get_or_create(slug=slug, defaults={
            'name': spec['name'], 'rank': spec['rank'], 'is_staff_role': spec['staff'],
            'is_system': True, 'dashboard_route': spec['dashboard']})
        if not created:
            # Ranks and the staff flag are security properties; they are always restored.
            Role.objects.filter(pk=role.pk).update(rank=spec['rank'], is_staff_role=spec['staff'], is_system=True)
        if created or reset_system_roles:
            role.permissions.set([perms[c] for c in spec['permissions']])
        elif slug == 'system_admin':
            role.permissions.set(perms.values())


def _is_access_marker(code):
    """portal.* and applicant.* only say which area a user lands in; they confer no administrative power,
    so they do not count towards the 'you must already hold what you grant' rule."""
    return code.startswith('portal.') or code == 'applicant.apply'


def can_grant_role(actor, role):
    """An actor may only hand out a role that is strictly below their own rank and whose
    permissions they already hold (no privilege escalation). System administrators may grant any role."""
    if actor.has_perm_code('roles.manage') and 'system_admin' in actor.role_slugs():
        return True
    if role.rank >= actor.top_rank():
        return False
    held = actor.permission_codes()
    needed = {c for c in role.permissions.values_list('codename', flat=True) if not _is_access_marker(c)}
    return needed <= held
