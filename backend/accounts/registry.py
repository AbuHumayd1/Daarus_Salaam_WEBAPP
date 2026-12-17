"""Permission and system-role registry.

The database is the source of truth at runtime. This registry seeds it (see sync_registry) and is the
single place where new permission codes are declared so that code and data cannot drift apart.
"""

PERMISSIONS = {
    'users.view': 'View user accounts',
    'users.invite': 'Invite staff and create accounts',
    'users.update': 'Edit user profiles',
    'users.suspend': 'Suspend and reactivate accounts',
    'roles.view': 'View roles and permissions',
    'roles.assign': 'Assign roles to users',
    'roles.manage': 'Change which permissions a role holds',
    'audit.view': 'View authentication audit events',
    'academics.view_unpublished': 'View unpublished academic records',
    'academics.manage': 'Create and edit programmes, cohorts and curriculum',
    'academics.publish': 'Publish, unpublish and archive programmes',
    'admissions.view_all': 'View all applications',
    'admissions.review': 'Review applications and request information',
    'admissions.decide': 'Approve or reject applications',
    'admissions.enrol': 'Confirm and manage enrolments',
    'admissions.notes': 'Write staff-only application notes',
    'finance.view': 'View invoices and payments',
    'finance.manage_fees': 'Configure fee records',
    'finance.issue_invoice': 'Issue and void invoices',
    'finance.record_payment': 'Record manual payments',
    'finance.refund': 'Record refunds',
    'finance.discount_approve': 'Approve scholarships and discounts',
    'finance.reports': 'View revenue and balance reports',
    'finance.audit_view': 'View finance audit logs',
    'portal.student': 'Access the student portal',
    'portal.instructor': 'Access the instructor portal',
    'portal.guardian': 'Access the guardian or sponsor view',
    'applicant.apply': 'Create and submit applications',
}

_ALL = list(PERMISSIONS)

# rank: higher outranks lower. staff: privileged roles that can never be self-assigned or publicly registered.
ROLES = {
    'system_admin': {'name': 'System Administrator', 'rank': 100, 'staff': True, 'dashboard': '/portal/admin', 'permissions': _ALL},
    'institute_admin': {
        'name': 'Institute Administrator', 'rank': 90, 'staff': True, 'dashboard': '/portal/admin',
        'permissions': [p for p in _ALL if p not in ('roles.manage',) and not p.startswith('portal.') and p != 'applicant.apply'],
    },
    'academic_admin': {
        'name': 'Academic Administrator', 'rank': 70, 'staff': True, 'dashboard': '/portal/academics',
        'permissions': ['users.view', 'roles.view', 'academics.view_unpublished', 'academics.manage', 'academics.publish', 'admissions.view_all'],
    },
    'admissions_officer': {
        'name': 'Admissions Officer', 'rank': 50, 'staff': True, 'dashboard': '/portal/admissions',
        'permissions': ['users.view', 'academics.view_unpublished', 'admissions.view_all', 'admissions.review', 'admissions.decide', 'admissions.enrol', 'admissions.notes'],
    },
    'finance_officer': {
        'name': 'Finance Officer', 'rank': 50, 'staff': True, 'dashboard': '/portal/finance',
        'permissions': ['users.view', 'academics.view_unpublished', 'finance.view', 'finance.manage_fees', 'finance.issue_invoice', 'finance.record_payment', 'finance.refund', 'finance.discount_approve', 'finance.reports', 'finance.audit_view'],
    },
    'instructor': {'name': 'Instructor', 'rank': 30, 'staff': True, 'dashboard': '/portal/instructor', 'permissions': ['portal.instructor']},
    'student': {'name': 'Student', 'rank': 10, 'staff': False, 'dashboard': '/portal/student', 'permissions': ['portal.student']},
    'guardian': {'name': 'Guardian or Sponsor', 'rank': 10, 'staff': False, 'dashboard': '/portal/guardian', 'permissions': ['portal.guardian']},
    'applicant': {'name': 'Applicant', 'rank': 5, 'staff': False, 'dashboard': '/apply', 'permissions': ['applicant.apply']},
}

SELF_REGISTRATION_ROLE = 'applicant'
