/** In-browser stand-in for the API, used only in demonstration builds. It mirrors the response shapes the screens expect; it does not exercise the real backend. */
import {ApiError, type Application, type Invoice, type Page, type Payment, type Receipt, type User} from '../lib/api';
import {DEMO_PASSWORD, DEMO_USERS, getState, PROGRAMMES, ROLE_LABELS, save, type AppRecord, type InvoiceRecord, type RoleKey} from './store';

const NOW = () => new Date().toISOString();
const fail = (status: number, detail: string, fields?: Record<string, string[]>): never => { throw new ApiError(status, detail, fields); };
const OPEN = ['submitted', 'under_review', 'info_requested', 'placement_pending'];

const roleOf = (token: string | null): RoleKey | null => { const key = token?.startsWith('demo:') ? token.slice(5) : ''; return key in ROLE_LABELS ? (key as RoleKey) : null; };
const need = (token: string | null, perm?: string): RoleKey => {
  const role = roleOf(token);
  if (!role) return fail(401, 'Authentication credentials were not provided.');
  if (perm && !DEMO_USERS[role].permissions.includes(perm)) return fail(403, 'You do not have permission to perform this action.');
  return role;
};

const history = (a: AppRecord, kind: string, to: string, message = '') => { a.history.push({kind, from: a.status, to, message, at: NOW()}); a.status = to; };
const publicApp = (a: AppRecord): Application => {
  const {owner: _o, applicant_name: _n, applicant_email: _e, notes: _no, information_requests: _i, ...rest} = a;
  return {...rest, open_information_request: a.status === 'info_requested' ? a.open_information_request : null};
};
const staffApp = (a: AppRecord) => ({
  ...publicApp(a), notes: a.notes, information_requests: a.information_requests,
  applicant: {full_name: a.applicant_name, email: a.applicant_email, phone: '+000 000 0000', country: 'Demoland', is_minor: false, guardian_name: '', guardian_relationship: '', guardian_phone: '', guardian_email: ''},
});
const findApp = (ref: string, owner?: 'applicant') => {
  const a = getState().apps.find(x => x.reference === ref && (!owner || x.owner === owner));
  return a ?? fail(404, 'Not found.');
};

function view(inv: InvoiceRecord): Invoice {
  const s = getState();
  const subtotal = inv.lines.reduce((n, l) => n + l.amount_minor, 0);
  const discount = (inv.adjustments ?? []).reduce((n, a) => n + a.amount_minor, 0);
  const total = subtotal - discount;
  const payments = s.payments.filter(p => p.invoice === inv.number);
  const paid = payments.filter(p => p.status === 'success').reduce((n, p) => n + p.amount_minor, 0);
  const outstanding = Math.max(total - paid, 0);
  const status = outstanding === 0 ? 'paid' : paid > 0 ? 'partially_paid' : inv.status;
  const {owner: _o, ...rest} = inv;
  return {...rest, status, subtotal_minor: subtotal, discount_minor: discount, total_minor: total, paid_minor: paid, refunded_minor: 0, outstanding_minor: outstanding, payments: payments.map(({owner: _p, ...p}) => p)};
}
const invoiceFor = (number: string, owner?: 'applicant') => getState().invoices.find(i => i.number === number && (!owner || i.owner === owner)) ?? fail(404, 'Not found.');

/** Mirrors the backend: a fully paid invoice for an approved application enrols the student. */
function settle(invoice: string) {
  const s = getState();
  const inv = s.invoices.find(i => i.number === invoice);
  if (!inv?.application) return;
  const a = s.apps.find(x => x.reference === inv.application);
  if (a && a.status === 'approved' && view(inv).outstanding_minor === 0) { history(a, 'enrolled', 'enrolled', 'Enrolled after payment (demo).'); a.assigned_cohort = 'Demo Cohort 2026-A'; }
}

export async function demoRequest<T>(method: string, rawPath: string, body: unknown, token: string | null): Promise<T> {
  await Promise.resolve();
  const [pathOnly, query = ''] = rawPath.split('?');
  const path = pathOnly.replace(/\/+$/, '');
  const params = new URLSearchParams(query);
  const data = (body ?? {}) as Record<string, any>;
  const s = getState();
  const out = (value: unknown) => { save(); return value as T; };
  let m: RegExpMatchArray | null;

  // ---- auth
  if (path === '/auth/login' && method === 'POST') {
    const role = (Object.keys(DEMO_USERS) as RoleKey[]).find(k => DEMO_USERS[k].email === String(data.email).trim().toLowerCase());
    if (!role || data.password !== DEMO_PASSWORD) return fail(401, 'Invalid email or password.');
    return out({token: `demo:${role}`, expires_at: '2099-01-01T00:00:00Z', user: DEMO_USERS[role]});
  }
  if (path === '/auth/me') return out(DEMO_USERS[need(token)] as User);
  if (path === '/auth/logout') return out(undefined);
  if (path === '/auth/register' && method === 'POST') {
    const fields: Record<string, string[]> = {};
    if (!String(data.full_name ?? '').trim()) fields.full_name = ['This field is required.'];
    if (!/^\S+@\S+\.\S+$/.test(String(data.email ?? ''))) fields.email = ['Enter a valid email address.'];
    if (String(data.password ?? '').length < 12) fields.password = ['This password is too short. It must contain at least 12 characters.'];
    if (Object.keys(fields).length) return fail(400, 'Please correct the highlighted fields.', fields);
    return out({detail: 'ok'});
  }
  if (path === '/auth/password/reset' && method === 'POST') return out({detail: 'ok'});
  if (['/auth/password/reset/confirm', '/auth/activate', '/auth/verify-email'].includes(path) && method === 'POST') {
    if (data.token !== 'demo-token') return fail(400, 'This link is invalid or has expired.');
    if (path !== '/auth/verify-email' && String(data.password ?? '').length < 12) return fail(400, 'Password too short.', {password: ['This password is too short. It must contain at least 12 characters.']});
    return out({detail: 'ok'});
  }

  // ---- public
  if (path === '/public/programmes') return out(PROGRAMMES);

  // ---- applicant: profile and applications
  if (path === '/admissions/profile') {
    need(token, 'applicant.apply');
    if (method === 'PUT') {
      if (data.is_minor && !String(data.guardian_name ?? '').trim()) return fail(400, 'Please correct the highlighted fields.', {guardian_name: ['Guardian name is required for students under 18.']});
      s.profile = {...s.profile, ...data};
    }
    return out(s.profile);
  }
  if (path === '/admissions/applications') {
    need(token, 'applicant.apply');
    if (method === 'GET') return out(s.apps.filter(a => a.owner === 'applicant').map(publicApp));
    const p = PROGRAMMES.find(x => x.slug === data.programme) ?? fail(400, 'Choose a programme.', {programme: ['Choose a programme.']});
    if (s.apps.some(a => a.owner === 'applicant' && a.programme.slug === p.slug && !['rejected', 'withdrawn'].includes(a.status))) return fail(400, 'You already have an active application for this programme.');
    s.counters.app += 1;
    const ref = `DS-DEMO-${String(s.counters.app).padStart(4, '0')}`;
    s.apps.push({reference: ref, owner: 'applicant', applicant_name: 'Amina Demo', applicant_email: 'applicant@demo.test', status: 'draft', programme: {slug: p.slug, name: p.name}, track: null, preferred_cohort: null, delivery_mode: data.delivery_mode ?? 'live', teaching_arrangement: data.teaching_arrangement ?? 'group', motivation: '', prior_learning: '', submitted_at: null, decided_at: null, decision_reason: '', created_at: NOW(), assigned_cohort: null, open_information_request: null, notes: [], information_requests: [], history: [{kind: 'created', from: '', to: 'draft', message: '', at: NOW()}]});
    return out(publicApp(s.apps[s.apps.length - 1]));
  }
  if ((m = path.match(/^\/admissions\/applications\/([^/]+)(?:\/(submit|withdraw|respond))?$/))) {
    need(token, 'applicant.apply');
    const a = findApp(decodeURIComponent(m[1]), 'applicant');
    const action = m[2];
    if (!action && method === 'GET') return out(publicApp(a));
    if (!action && method === 'PATCH') { if (a.status !== 'draft') return fail(400, 'Only drafts can be edited.'); a.motivation = String(data.motivation ?? ''); a.prior_learning = String(data.prior_learning ?? ''); return out(publicApp(a)); }
    if (action === 'submit') {
      if (a.status !== 'draft') return fail(400, 'This application has already been submitted.');
      if (!a.motivation.trim()) return fail(400, 'Please complete the highlighted fields.', {motivation: ['Tell us why you want to study this programme before submitting.']});
      a.submitted_at = NOW(); history(a, 'submitted', 'submitted'); return out(publicApp(a));
    }
    if (action === 'withdraw') {
      if (!['draft', ...OPEN, 'approved'].includes(a.status)) return fail(400, 'This application can no longer be withdrawn.');
      history(a, 'withdrawn', 'withdrawn'); return out(publicApp(a));
    }
    if (action === 'respond') {
      if (a.status !== 'info_requested') return fail(400, 'No information has been requested.');
      const req = a.information_requests[a.information_requests.length - 1];
      if (req) { req.response = String(data.response ?? ''); req.responded_at = NOW(); }
      history(a, 'info_provided', 'under_review', String(data.response ?? '')); return out(publicApp(a));
    }
  }

  // ---- applicant: invoices and payments
  if (path === '/finance/my/invoices') { need(token, 'applicant.apply'); return out(s.invoices.filter(i => i.owner === 'applicant').map(view)); }
  if ((m = path.match(/^\/finance\/my\/invoices\/([^/]+)(\/pay)?$/))) {
    need(token, 'applicant.apply');
    const inv = invoiceFor(decodeURIComponent(m[1]), 'applicant');
    if (!m[2]) return out(view(inv));
    const v = view(inv);
    if (v.outstanding_minor <= 0) return fail(400, 'This invoice has no outstanding balance.');
    s.counters.payment += 1;
    const reference = `DEMO-PAY-${String(s.counters.payment).padStart(4, '0')}`;
    s.payments.push({reference, owner: 'applicant', invoice: inv.number, provider: 'demo', method: '', status: 'pending', amount_minor: v.outstanding_minor, currency: inv.currency, paid_at: null, receipt_number: '', sponsor_name: '', created_at: NOW()});
    return out({reference, authorization_url: `/portal/demo-checkout?reference=${reference}`});
  }
  if ((m = path.match(/^\/finance\/my\/payments\/([^/]+)\/(verify|receipt)$/))) {
    need(token, 'applicant.apply');
    const p = s.payments.find(x => x.reference === decodeURIComponent(m![1]) && x.owner === 'applicant') ?? fail(404, 'Not found.');
    if (m[2] === 'verify') { const {owner: _o, ...rest} = p; return out(rest as Payment); }
    if (p.status !== 'success') return fail(404, 'No receipt: this payment was not successful.');
    const receipt: Receipt = {receipt_number: p.receipt_number, reference: p.reference, paid_at: p.paid_at!, amount_minor: p.amount_minor, currency: p.currency, method: p.method, invoice: p.invoice, payer: 'Amina Demo', sponsor_name: p.sponsor_name, refunded_minor: 0};
    return out(receipt);
  }

  // ---- staff: admissions
  if (path === '/admissions/staff/applications' && method === 'GET') {
    need(token, 'admissions.view_all');
    const status = params.get('status'); const q = (params.get('q') ?? '').toLowerCase();
    const rows = s.apps.filter(a => a.status !== 'draft' && (!status || a.status === status) && (!q || `${a.applicant_name} ${a.applicant_email} ${a.reference}`.toLowerCase().includes(q)))
      .map(a => ({reference: a.reference, status: a.status, programme: a.programme.name, applicant: a.applicant_name, email: a.applicant_email, submitted_at: a.submitted_at, created_at: a.created_at}));
    return out({count: rows.length, next: null, previous: null, results: rows} satisfies Page<unknown>);
  }
  if ((m = path.match(/^\/admissions\/staff\/applications\/([^/]+)(?:\/(review|request-info|approve|reject|notes))?$/))) {
    need(token, 'admissions.view_all');
    const a = findApp(decodeURIComponent(m[1]));
    const action = m[2];
    if (!action) return out(staffApp(a));
    const actor = DEMO_USERS[roleOf(token)!].full_name;
    if (action === 'notes') { need(token, 'admissions.notes'); a.notes.push({author: actor, body: String(data.body ?? ''), at: NOW()}); return out(staffApp(a)); }
    if (action === 'review') { need(token, 'admissions.review'); if (a.status !== 'submitted') return fail(400, 'Only submitted applications can be moved to review.'); history(a, 'review_started', 'under_review'); return out(staffApp(a)); }
    if (action === 'request-info') {
      need(token, 'admissions.review'); if (!OPEN.includes(a.status)) return fail(400, 'This application is not open for review.');
      const message = String(data.message ?? '').trim(); if (!message) return fail(400, 'Write the question for the applicant.', {message: ['This field is required.']});
      a.open_information_request = {message, requested_at: NOW()}; a.information_requests.push({message, response: '', requested_at: NOW(), responded_at: null}); history(a, 'info_requested', 'info_requested', message); return out(staffApp(a));
    }
    need(token, 'admissions.decide');
    if (!OPEN.includes(a.status)) return fail(400, 'This application is not open for a decision.');
    if (action === 'approve') {
      a.decided_at = NOW(); a.decision_reason = String(data.reason ?? '') || 'Approved (demo decision).'; history(a, 'approved', 'approved', a.decision_reason);
      if (!s.invoices.some(i => i.application === a.reference)) {
        s.counters.invoice += 1;
        s.invoices.push({number: `INV-DEMO-${String(s.counters.invoice).padStart(4, '0')}`, owner: a.owner, kind: 'registration', status: 'issued', currency: 'NGN', due_date: null, created_at: NOW(), application: a.reference, lines: [{description: 'Demo registration fee (not a real fee)', amount_minor: 100000}], adjustments: []});
      }
      return out(staffApp(a));
    }
    if (action === 'reject') {
      if (!String(data.reason ?? '').trim()) return fail(400, 'A reason is required.', {reason: ['A reason is required to reject an application.']});
      a.decided_at = NOW(); a.decision_reason = String(data.reason); history(a, 'rejected', 'rejected', a.decision_reason); return out(staffApp(a));
    }
  }

  // ---- staff: finance
  if (path === '/finance/invoices') { need(token, 'finance.view'); const rows = s.invoices.map(view); return out({count: rows.length, next: null, previous: null, results: rows} satisfies Page<Invoice>); }
  if (path === '/finance/reports/revenue') {
    need(token, 'finance.reports');
    const gross = s.payments.filter(p => p.status === 'success').reduce((n, p) => n + p.amount_minor, 0);
    return out({from: '2026-01-01', to: '2026-12-31', gross_minor: gross, refunds_minor: 0, net_minor: gross});
  }
  if (path === '/finance/reports/reconciliation') { need(token, 'finance.reports'); return out([{type: 'sample_discrepancy', invoice: 'INV-DEMO-0004', note: 'Synthetic example for the demo only'}]); }

  // demo-only helpers used by the checkout page
  return fail(404, 'Not found.');
}

/** Used by the demo checkout page to complete or abandon a pending synthetic payment. */
export function completeDemoPayment(reference: string, outcome: 'success' | 'abandoned') {
  const s = getState();
  const p = s.payments.find(x => x.reference === reference);
  if (!p || p.status !== 'pending') return;
  p.status = outcome;
  if (outcome === 'success') {
    s.counters.receipt += 1;
    p.paid_at = NOW(); p.method = 'card'; p.receipt_number = `RCT-DEMO-${String(s.counters.receipt).padStart(4, '0')}`;
    settle(p.invoice);
  }
  save();
}
